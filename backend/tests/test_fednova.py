"""FedNova: the normalized averaging step, the run config and full runs against FedAvg."""

from __future__ import annotations

from pathlib import Path

import pytest
import torch
from pydantic import ValidationError
from test_fault_injection import CLIENTS, _write_split

from cfl.coordinator.aggregator import global_model_key
from cfl.coordinator.config import RunConfig
from cfl.coordinator.coordinator import round_config
from cfl.coordinator.state_store import RunStatus
from cfl.core.serialization import bytes_to_state_dict
from cfl.core.strategy import ClientUpdate, FedAvg, FedNova, build_strategy
from cfl.simulation.runner import run_simulation

GLOBAL = {"w": torch.tensor([0.0, 1.0])}


def _update(cid: str, w: list[float], n: int) -> ClientUpdate:
    return ClientUpdate(cid, {"w": torch.tensor(w)}, n)


# --- the aggregation step ---------------------------------------------------------------


def test_matches_hand_computed_fednova_step():
    # batch_size 4: 10 samples -> 3 local steps, 4 samples -> 1 local step
    updates = [_update("a", [3.0, 4.0], 10), _update("b", [2.0, -1.0], 4)]
    p_a, p_b = 10 / 14, 4 / 14
    tau_eff = p_a * 3 + p_b * 1
    expected = torch.tensor(
        [
            0.0 + tau_eff * (p_a * (3.0 - 0.0) / 3 + p_b * (2.0 - 0.0) / 1),
            1.0 + tau_eff * (p_a * (4.0 - 1.0) / 3 + p_b * (-1.0 - 1.0) / 1),
        ]
    )
    new = FedNova(local_epochs=1, batch_size=4).aggregate(GLOBAL, updates)
    assert torch.allclose(new["w"], expected)
    # the client with fewer steps counts for more than in FedAvg
    assert not torch.allclose(new["w"], FedAvg().aggregate(GLOBAL, updates)["w"])


def test_equal_step_counts_give_the_fedavg_model():
    updates = [_update("a", [3.0, 4.0], 8), _update("b", [2.0, -1.0], 7)]  # 2 steps each
    fednova = FedNova(local_epochs=3, batch_size=4).aggregate(GLOBAL, updates)
    assert torch.allclose(fednova["w"], FedAvg().aggregate(GLOBAL, updates)["w"])


def test_local_epochs_scale_every_client_alike_and_leave_the_model_unchanged():
    updates = [_update("a", [3.0, 4.0], 10), _update("b", [2.0, -1.0], 4)]
    one = FedNova(local_epochs=1, batch_size=4).aggregate(GLOBAL, updates)
    five = FedNova(local_epochs=5, batch_size=4).aggregate(GLOBAL, updates)
    assert torch.allclose(one["w"], five["w"])


def test_local_steps_round_up_partial_batches():
    strategy = FedNova(local_epochs=2, batch_size=64)
    assert [strategy.local_steps(n) for n in (1, 64, 65, 1156)] == [2, 2, 4, 38]


def test_non_float_tensors_take_the_sample_weighted_average():
    global_weights = {"w": torch.zeros(2), "count": torch.tensor([0])}
    updates = [
        ClientUpdate("a", {"w": torch.ones(2), "count": torch.tensor([2])}, 1),
        ClientUpdate("b", {"w": torch.ones(2), "count": torch.tensor([4])}, 1),
    ]
    new = FedNova(batch_size=1).aggregate(global_weights, updates)
    assert new["count"].dtype == torch.int64 and new["count"].item() == 3
    assert torch.allclose(new["w"], torch.ones(2))


def test_updates_that_do_not_fit_the_global_model_are_refused():
    with pytest.raises(ValueError, match="global model"):
        FedNova().aggregate({"other": torch.zeros(2)}, [_update("a", [1.0, 1.0], 5)])
    with pytest.raises(ValueError, match="mismatching"):
        FedNova().aggregate(
            GLOBAL, [_update("a", [1.0, 1.0], 5), ClientUpdate("b", {"x": torch.zeros(2)}, 5)]
        )


@pytest.mark.parametrize("kwargs", [{"local_epochs": 0}, {"batch_size": 0}])
def test_invalid_settings_are_refused(kwargs):
    with pytest.raises(ValueError):
        FedNova(**kwargs)


def test_build_strategy_and_client_side():
    strategy = build_strategy("fednova", local_epochs=2, batch_size=32)
    assert isinstance(strategy, FedNova) and strategy.name == "fednova"
    assert (strategy.local_epochs, strategy.batch_size) == (2, 32)
    assert not strategy.has_server_state
    assert strategy.client_config() == {}  # clients train exactly as in FedAvg


# --- run config ---------------------------------------------------------------------------


def _config_dict(
    strategy: dict, privacy: dict | None = None, num_clients: int = len(CLIENTS)
) -> dict:
    config = {
        "run": {"name": "fednova", "seed": 42, "mode": "simulation"},
        "task": {"name": "text", "data_dir": "data/text", "num_clients": num_clients},
        "strategy": strategy,
        "rounds": {
            "num_rounds": 3,
            "client_fraction": 1.0,
            "min_participants": num_clients,
            "round_deadline_s": 60,
        },
        "client": {"local_epochs": 2, "batch_size": 8, "learning_rate": 0.01},
    }
    if privacy is not None:
        config["privacy"] = privacy
    return config


def test_fednova_config_counts_steps_with_the_client_settings():
    config = RunConfig.model_validate(_config_dict({"name": "fednova"}))
    strategy = config.build_strategy()
    assert isinstance(strategy, FedNova)
    assert (strategy.local_epochs, strategy.batch_size) == (2, 8)
    assert round_config(config)["strategy"] == "fednova"
    assert round_config(config)["proximal_mu"] == 0.0
    assert config.model_dump()["strategy"] == {"name": "fednova", "mu": None}


@pytest.mark.parametrize(
    "strategy", [{"name": "fednova", "mu": 0.1}, {"name": "fednova", "server_lr": 0.01}]
)
def test_settings_of_other_strategies_are_refused(strategy):
    with pytest.raises(ValidationError):
        RunConfig.model_validate(_config_dict(strategy))


def test_fednova_with_privacy_is_refused():
    with pytest.raises(ValidationError, match="fednova does not support privacy"):
        RunConfig.model_validate(_config_dict({"name": "fednova"}, {"enabled": True}))


# --- full runs ----------------------------------------------------------------------------


def _repo(root: Path, train_rows: list[int]) -> Path:
    parts = root / "data" / "text" / "partitions" / "sms_spam"
    for index, (client, rows) in enumerate(zip(CLIENTS, train_rows, strict=True)):
        _write_split(parts / client / "train.csv", rows, offset=index)
        for split in ("val", "test"):
            _write_split(parts / client / f"{split}.csv", 6, offset=index)
    _write_split(parts / "test.csv", 9, offset=7)
    return root


def _final_model(repo_root: Path, strategy: str) -> dict[str, torch.Tensor]:
    config = RunConfig.model_validate(_config_dict({"name": strategy}))
    result = run_simulation(config, repo_root=repo_root)
    assert result.run.status is RunStatus.COMPLETED and result.run.model_version == 3
    assert sorted(result.verified_by) == CLIENTS
    return bytes_to_state_dict(result.models.get(global_model_key(result.run.run_id, 3)))


def test_fednova_run_matches_fedavg_when_clients_run_the_same_number_of_steps(tmp_path):
    repo_root = _repo(tmp_path, [16, 16, 16, 16])
    fednova, fedavg = _final_model(repo_root, "fednova"), _final_model(repo_root, "fedavg")
    for key in fedavg:
        assert torch.allclose(fednova[key], fedavg[key], atol=1e-6), key


def test_fednova_run_differs_from_fedavg_when_step_counts_differ(tmp_path):
    repo_root = _repo(tmp_path, [8, 16, 40, 24])  # 2, 4, 10 and 6 local steps
    fednova, fedavg = _final_model(repo_root, "fednova"), _final_model(repo_root, "fedavg")
    assert any(not torch.allclose(fednova[k], fedavg[k]) for k in fedavg)
