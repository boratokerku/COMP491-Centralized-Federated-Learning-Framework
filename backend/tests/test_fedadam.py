"""FedAdam: the server optimizer step, its state between rounds, the run config and a full run.

FedAdam is the only strategy with server state (m and v). The aggregator stores that state next
to every global model version, so these tests also check what the other strategies get for
free: a rerun of a round gives the same model, and a coordinator crash does not change the
result of the run.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import torch
from pydantic import ValidationError
from test_aggregator import RUN, Round, _aggregator, _perturbed
from test_fault_injection import CLIENTS, Federation, _write_split

from cfl.coordinator.aggregator import (
    Aggregator,
    FailureReason,
    RoundInput,
    global_model_key,
    server_state_key,
)
from cfl.coordinator.config import RunConfig
from cfl.coordinator.coordinator import round_config
from cfl.coordinator.state import RoundState
from cfl.coordinator.state_store import RunStatus
from cfl.core.serialization import bytes_to_state_dict, sha256
from cfl.core.strategy import ClientUpdate, FedAdam, build_strategy

# --- the optimizer step -----------------------------------------------------------------


def _updates(*values_and_samples: tuple[float, int]) -> list[ClientUpdate]:
    return [
        ClientUpdate(f"c{i}", {"w": torch.tensor([float(v), -float(v)])}, n)
        for i, (v, n) in enumerate(values_and_samples)
    ]


def test_first_round_matches_hand_computed_adam_step():
    strategy = FedAdam(server_lr=0.1, beta1=0.9, beta2=0.99, tau=1e-3)
    global_weights = {"w": torch.tensor([0.0, 0.0])}
    # weighted average = (1*10 + 3*30) / 40 = 2.5, so delta = [2.5, -2.5]
    new, state = strategy.aggregate_with_state(global_weights, _updates((1, 10), (3, 30)), {})

    m = 0.1 * 2.5  # (1 - beta1) * delta
    v = 0.01 * 2.5**2  # (1 - beta2) * delta^2
    step = 0.1 * m / (v**0.5 + 1e-3)
    assert torch.allclose(new["w"], torch.tensor([step, -step]))
    assert torch.allclose(state["m.w"], torch.tensor([m, -m]))
    assert torch.allclose(state["v.w"], torch.tensor([v, v]))


def test_second_round_uses_the_state_of_the_first():
    strategy = FedAdam(server_lr=0.1)
    w0 = {"w": torch.tensor([0.0, 0.0])}
    w1, s1 = strategy.aggregate_with_state(w0, _updates((1.0, 1)), {})
    w2, s2 = strategy.aggregate_with_state(w1, _updates((1.0, 1)), s1)

    delta = 1.0 - w1["w"][0].item()
    m = 0.9 * s1["m.w"][0].item() + 0.1 * delta
    v = 0.99 * s1["v.w"][0].item() + 0.01 * delta**2
    expected = w1["w"][0].item() + 0.1 * m / (v**0.5 + 1e-3)
    assert w2["w"][0].item() == pytest.approx(expected, rel=1e-6)
    assert s2["m.w"][0].item() == pytest.approx(m, rel=1e-6)
    # Without state the second step would be a fresh first step: momentum must make it differ.
    fresh, _ = strategy.aggregate_with_state(w1, _updates((1.0, 1)), {})
    assert not torch.allclose(fresh["w"], w2["w"])


def test_zero_delta_leaves_fresh_parameters_unchanged():
    w = {"w": torch.tensor([0.5, -0.5])}
    new, state = FedAdam(server_lr=0.1).aggregate_with_state(w, _updates((0.5, 4)), {})
    assert torch.equal(new["w"], w["w"])
    assert torch.equal(state["m.w"], torch.zeros(2)) and torch.equal(state["v.w"], torch.zeros(2))


def test_non_float_tensors_take_the_plain_average_and_have_no_state():
    w = {"w": torch.zeros(2), "count": torch.tensor([0])}
    updates = [
        ClientUpdate("a", {"w": torch.ones(2), "count": torch.tensor([2])}, 1),
        ClientUpdate("b", {"w": torch.ones(2), "count": torch.tensor([4])}, 1),
    ]
    new, state = FedAdam(server_lr=0.1).aggregate_with_state(w, updates, {})
    assert new["count"].dtype == torch.int64 and new["count"].item() == 3
    assert set(state) == {"m.w", "v.w"}


def test_state_that_does_not_fit_the_model_is_refused():
    strategy = FedAdam(server_lr=0.1)
    w = {"w": torch.zeros(2)}
    with pytest.raises(ValueError, match="does not match"):
        strategy.aggregate_with_state(w, _updates((1, 1)), {"m.other": torch.zeros(2)})
    with pytest.raises(ValueError, match="wrong shape"):
        strategy.aggregate_with_state(
            w, _updates((1, 1)), {"m.w": torch.zeros(3), "v.w": torch.zeros(3)}
        )


@pytest.mark.parametrize(
    "kwargs",
    [{"server_lr": 0}, {"server_lr": 0.1, "beta1": 1.0}, {"server_lr": 0.1, "tau": 0}],
)
def test_invalid_hyperparameters_are_refused(kwargs):
    with pytest.raises(ValueError):
        FedAdam(**kwargs)


def test_build_strategy_and_client_side():
    strategy = build_strategy("fedadam", server_lr=0.03, tau=1e-4)
    assert isinstance(strategy, FedAdam) and strategy.has_server_state
    assert (strategy.server_lr, strategy.beta1, strategy.beta2, strategy.tau) == (
        0.03,
        0.9,
        0.99,
        1e-4,
    )
    assert strategy.client_config() == {}  # clients train exactly as in FedAvg
    assert not build_strategy("fedavg").has_server_state


# --- state between rounds in the aggregator -----------------------------------------------


def _round_two(r: Round, round_one_version: int = 1) -> RoundInput:
    """Round 2 reads model v1 that round 1 wrote and has the same two clients upload again."""
    data = r.store.get(global_model_key(RUN, round_one_version))
    updates = [r.upload("a", _perturbed(11), version=1), r.upload("b", _perturbed(12), version=1)]
    return RoundInput(
        run_id=RUN,
        round_id=2,
        input_version=1,
        input_key=global_model_key(RUN, 1),
        input_sha256=sha256(data),
        updates=updates,
        min_participants=2,
    )


def test_aggregator_keeps_fedadam_state_with_each_model_version():
    r = Round()
    r.upload("a", _perturbed(1))
    r.upload("b", _perturbed(2))
    aggregator = _aggregator(r.store, strategy=FedAdam(server_lr=0.01))

    first = aggregator.aggregate(r.input())
    assert first.state is RoundState.DONE
    state_v1 = bytes_to_state_dict(r.store.get(server_state_key(RUN, 1)))
    model_v1 = bytes_to_state_dict(r.store.get(first.output_key))
    assert set(state_v1) == {f"{p}.{k}" for k in model_v1 for p in ("m", "v")}

    second = aggregator.aggregate(_round_two(r))
    assert second.state is RoundState.DONE and second.output_version == 2
    assert r.store.exists(server_state_key(RUN, 2))

    # A rerun of round 2 (coordinator crash while aggregating) reads state v1 again and
    # writes byte-identical outputs.
    rerun = _aggregator(r.store, strategy=FedAdam(server_lr=0.01)).aggregate(_round_two(r))
    assert rerun.output_sha256 == second.output_sha256


def test_fedavg_writes_no_server_state():
    r = Round()
    r.upload("a")
    r.upload("b")
    assert _aggregator(r.store).aggregate(r.input()).state is RoundState.DONE
    assert not r.store.exists(server_state_key(RUN, 1))


def test_lost_server_state_fails_the_round_instead_of_restarting_adam():
    r = Round()
    r.upload("a", _perturbed(1))
    r.upload("b", _perturbed(2))
    aggregator = _aggregator(r.store, strategy=FedAdam(server_lr=0.01))
    assert aggregator.aggregate(r.input()).state is RoundState.DONE
    r.store.delete(server_state_key(RUN, 1))

    result = aggregator.aggregate(_round_two(r))
    assert result.state is RoundState.FAILED
    assert result.reason is FailureReason.INPUT_MODEL_INVALID
    assert "server state" in result.detail
    assert not r.store.exists(global_model_key(RUN, 2))


# --- run config --------------------------------------------------------------------------


def _config_dict(strategy: dict, privacy: dict | None = None) -> dict:
    config = {
        "run": {"name": "fedadam", "seed": 42, "mode": "simulation"},
        "task": {"name": "text", "data_dir": "data/text", "num_clients": len(CLIENTS)},
        "strategy": strategy,
        "rounds": {
            "num_rounds": 3,
            "client_fraction": 1.0,
            "min_participants": 3,
            "round_deadline_s": 60,
            "max_num_samples": 100,
        },
        "client": {"local_epochs": 1, "batch_size": 8, "learning_rate": 0.01},
    }
    if privacy is not None:
        config["privacy"] = privacy
    return config


def test_fedadam_config_is_validated():
    config = RunConfig.model_validate(_config_dict({"name": "fedadam", "server_lr": 0.01}))
    assert config.strategy.strategy_kwargs() == {"server_lr": 0.01}
    assert round_config(config)["strategy"] == "fedadam"
    assert round_config(config)["proximal_mu"] == 0.0

    bad = [
        {"name": "fedadam"},  # server_lr is required
        {"name": "fedadam", "server_lr": 0.01, "mu": 0.1},  # mu belongs to fedprox
        {"name": "fedavg", "server_lr": 0.01},  # server optimizer settings belong to fedadam
        {"name": "fedprox", "mu": 0.01, "tau": 1e-3},
        {"name": "fedadam", "server_lr": 0.01, "beta2": 1.0},
    ]
    for strategy in bad:
        with pytest.raises(ValidationError):
            RunConfig.model_validate(_config_dict(strategy))


def test_fedadam_with_privacy_is_refused_for_now():
    privacy = {"enabled": True, "secagg_enabled": False}
    with pytest.raises(ValidationError, match="fedadam does not support privacy"):
        RunConfig.model_validate(_config_dict({"name": "fedadam", "server_lr": 0.01}, privacy))


def test_fingerprint_of_existing_strategies_is_unchanged():
    """The FedAdam settings are left out of fedavg/fedprox configs, so their recorded
    config_sha256 stays what it was before FedAdam was added."""
    config = RunConfig.model_validate(_config_dict({"name": "fedprox", "mu": 0.01}))
    assert config.model_dump()["strategy"] == {"name": "fedprox", "mu": 0.01}
    fedadam = RunConfig.model_validate(
        _config_dict({"name": "fedadam", "server_lr": 0.01, "beta1": 0.8})
    )
    assert fedadam.model_dump()["strategy"] == {
        "name": "fedadam",
        "mu": None,
        "server_lr": 0.01,
        "beta1": 0.8,
    }


# --- full run ----------------------------------------------------------------------------


@pytest.fixture
def repo_root(tmp_path: Path) -> Path:
    parts = tmp_path / "data" / "text" / "partitions" / "sms_spam"
    for index, client in enumerate(CLIENTS):
        for split, rows in (("train", 12), ("val", 6), ("test", 6)):
            _write_split(parts / client / f"{split}.csv", rows, offset=index)
    _write_split(parts / "test.csv", 9, offset=7)
    return tmp_path


def _fedadam_run(repo_root: Path, sites: Path) -> Federation:
    config = RunConfig.model_validate(_config_dict({"name": "fedadam", "server_lr": 0.01}))
    return Federation(repo_root, sites, config)


def test_fedadam_run_completes_and_every_site_verifies_the_final_model(repo_root, tmp_path):
    fed = _fedadam_run(repo_root, tmp_path / "run")
    assert fed.run_to_end() is RunStatus.COMPLETED
    run = fed.state.get_run(fed.run_id)
    assert run.strategy == "fedadam" and run.model_version == 3
    for version in (1, 2, 3):
        assert fed.models.exists(server_state_key(fed.run_id, version))
    assert fed.verified_final() == set(CLIENTS)


def test_coordinator_crash_during_fedadam_aggregation_gives_the_same_final_model(
    repo_root, tmp_path, monkeypatch
):
    """Round 2 is aggregated twice (once before the crash, once after the restart); with the
    state stored per model version the run ends with the same model as an uninterrupted run."""
    clean = _fedadam_run(repo_root, tmp_path / "clean")
    assert clean.run_to_end() is RunStatus.COMPLETED

    fed = _fedadam_run(repo_root, tmp_path / "crash")
    assert fed.step().name == "OPENED"
    fed.clients_step()
    assert fed.step().name == "DONE"  # round 1
    assert fed.step().name == "OPENED"
    fed.clients_step()

    original = Aggregator.aggregate
    crashed = []

    def aggregate_then_crash(self, round_input):
        result = original(self, round_input)  # round 2's model and state are written ...
        if not crashed:
            crashed.append(round_input.round_id)
            raise SystemExit("coordinator killed before recording the round")  # ... not recorded
        return result

    monkeypatch.setattr(Aggregator, "aggregate", aggregate_then_crash)
    with pytest.raises(SystemExit):
        fed.step()
    assert crashed == [2]
    assert fed.round(2).state is RoundState.AGGREGATING
    assert fed.models.exists(server_state_key(fed.run_id, 2))  # already written once

    fed.restart_coordinator()
    assert fed.run_to_end() is RunStatus.COMPLETED

    def final_sha(f: Federation) -> str:
        return sha256(f.models.get(global_model_key(f.run_id, 3)))

    assert final_sha(fed) == final_sha(clean)
