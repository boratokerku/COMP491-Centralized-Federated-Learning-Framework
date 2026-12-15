"""FedNova: the normalized averaging step, the run config, the privacy extension and full runs
against FedAvg."""

from __future__ import annotations

from pathlib import Path

import pytest
import torch
from pydantic import ValidationError
from test_aggregator import RUN, Round, _aggregator, _perturbed
from test_fault_injection import CLIENTS, _write_split

from cfl.coordinator.aggregator import RoundInput, global_model_key
from cfl.coordinator.config import RunConfig
from cfl.coordinator.coordinator import round_config
from cfl.coordinator.state import RoundState
from cfl.coordinator.state_store import RunStatus
from cfl.core.privacy import normalize_by_local_steps, quantize_state_dict
from cfl.core.secagg import KeyPair, apply_masks, generate_self_mask_seed, round_context
from cfl.core.serialization import bytes_to_state_dict, state_dict_to_bytes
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
    # clients train exactly as in FedAvg; the flag is only read with the privacy extension
    assert strategy.client_config() == {"normalize_delta_by_steps": True}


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


def test_fednova_with_privacy_is_a_valid_config():
    privacy = {"enabled": True, "secagg_enabled": True}
    config = RunConfig.model_validate(_config_dict({"name": "fednova"}, privacy))
    assert round_config(config)["normalize_delta_by_steps"] is True


# --- with the privacy extension ----------------------------------------------------------


def test_client_divides_its_delta_by_its_local_steps_only_when_asked():
    delta = {"w": torch.tensor([4.0, -8.0]), "count": torch.tensor([3])}
    fedavg_config = {"local_epochs": 2, "batch_size": 10}
    assert normalize_by_local_steps(delta, fedavg_config, 25) is delta
    config = {**fedavg_config, "normalize_delta_by_steps": True}  # 2 x ceil(25 / 10) = 6 steps
    out = normalize_by_local_steps(delta, config, 25)
    assert torch.allclose(out["w"], torch.tensor([4.0, -8.0]) / 6)
    assert torch.equal(out["count"], delta["count"])


def test_privacy_delta_scale_is_the_trust_weighted_step_count():
    strategy = FedNova(local_epochs=1, batch_size=4)
    updates = [_update("a", [0.0, 0.0], 10), _update("b", [0.0, 0.0], 4)]  # 3 and 1 steps
    # the trust weights are renormalized over the clients in the sum (a dropout left 0.8)
    assert strategy.privacy_delta_scale(updates, {"a": 0.6, "b": 0.2, "c": 0.2}) == (
        pytest.approx(0.75 * 3 + 0.25 * 1)
    )
    with pytest.raises(ValueError, match="trust weights"):
        strategy.privacy_delta_scale(updates, None)
    with pytest.raises(ValueError, match="no trust weight"):
        strategy.privacy_delta_scale(updates, {"a": 1.0})
    assert FedAvg().privacy_delta_scale(updates, None) == 1.0


def _privacy_round(r: Round, deltas: dict, samples: dict, alphas: dict, secagg: bool):
    """Clients upload trust-weighted deltas, as with privacy.enabled; with SecAgg+ quantized
    and masked so that only their sum can be recovered."""
    ids = sorted(deltas)
    ctx = round_context(RUN, 1)
    keys = {cid: KeyPair.generate() for cid in ids}
    public = {cid: k.public_bytes for cid, k in keys.items()}
    seeds = {cid: generate_self_mask_seed() for cid in ids}
    for cid in ids:
        payload = deltas[cid]
        if secagg:
            payload = apply_masks(
                quantize_state_dict(payload), cid, keys[cid], ids, public, ctx, seeds[cid]
            )
        r.upload(cid, data=state_dict_to_bytes(payload), num_samples=samples[cid])
    base = r.input()
    extra = {"secagg_self_seeds": seeds, "secagg_surviving_public_keys": public} if secagg else {}
    return RoundInput(
        **{
            **base.__dict__,
            "privacy_delta": True,
            "secagg_enabled": secagg,
            "trust_weights": alphas,
            **extra,
        }
    )


@pytest.mark.parametrize("secagg", [False, True], ids=["dp_only", "secagg"])
def test_privacy_round_gives_the_fednova_model(secagg):
    """Without clipping and noise, and with trust weights equal to the sample shares, the
    privacy path (clients normalize, server rescales the sum) must give the same model as
    FedNova on the client models."""
    r = Round()
    g0 = bytes_to_state_dict(r.store.get(r.input_key))
    samples = {"a": 30, "b": 10, "c": 60}  # batch_size 8: 4, 2 and 8 local steps
    models = {cid: _perturbed(i + 1) for i, cid in enumerate(samples)}
    alphas = {cid: n / 100 for cid, n in samples.items()}
    config = {"local_epochs": 1, "batch_size": 8, "normalize_delta_by_steps": True}
    deltas = {}
    for cid, w in models.items():
        delta = {k: w[k] - g0[k] for k in g0}
        delta = normalize_by_local_steps(delta, config, samples[cid])
        deltas[cid] = {k: v * alphas[cid] for k, v in delta.items()}

    strategy = FedNova(local_epochs=1, batch_size=8)
    round_input = _privacy_round(r, deltas, samples, alphas, secagg)
    result = _aggregator(r.store, strategy=strategy).aggregate(round_input)
    assert result.state is RoundState.DONE

    expected = strategy.aggregate(
        g0, [ClientUpdate(cid, w, samples[cid]) for cid, w in models.items()]
    )
    fedavg = FedAvg().aggregate(
        g0, [ClientUpdate(cid, w, samples[cid]) for cid, w in models.items()]
    )
    out = bytes_to_state_dict(r.store.get(result.output_key))
    for k in g0:
        torch.testing.assert_close(out[k], expected[k], atol=1e-6, rtol=1e-5)
    assert not torch.allclose(out["fc1.weight"], fedavg["fc1.weight"], atol=1e-4)


def test_fednova_run_with_secagg_and_dp_completes(tmp_path):
    repo_root = _repo(tmp_path, [8, 16, 40, 24])
    privacy = {"enabled": True, "clip_norm": 2.0, "base_noise_std": 0.005, "secagg_enabled": True}
    config = RunConfig.model_validate(_config_dict({"name": "fednova"}, privacy))
    result = run_simulation(config, repo_root=repo_root)
    assert result.run.status is RunStatus.COMPLETED and result.run.model_version == 3
    assert sorted(result.verified_by) == CLIENTS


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


def test_harmonic_fednova_is_convex_and_matches_privacy_path():
    # Extreme step imbalance (1 step vs 20 steps): arithmetic tau_eff gives weight sum > 2,
    # whereas harmonic tau_eff guarantees convex weights summing to 1.0.
    updates = [_update("a", [10.0, -5.0], 4), _update("b", [2.0, 3.0], 80)]
    strategy = FedNova(local_epochs=1, batch_size=4, step_normalization="harmonic")
    p_a, p_b = 4 / 84, 80 / 84
    raw_a, raw_b = p_a / 1, p_b / 20
    w_a, w_b = raw_a / (raw_a + raw_b), raw_b / (raw_a + raw_b)
    assert w_a + w_b == pytest.approx(1.0)
    expected = torch.tensor(
        [
            0.0 + w_a * (10.0 - 0.0) + w_b * (2.0 - 0.0),
            1.0 + w_a * (-5.0 - 1.0) + w_b * (3.0 - 1.0),
        ]
    )
    out = strategy.aggregate(GLOBAL, updates)
    assert torch.allclose(out["w"], expected)

    # Same step counts still collapse to FedAvg.
    equal = [_update("a", [3.0, 4.0], 8), _update("b", [2.0, -1.0], 7)]
    assert torch.allclose(
        strategy.aggregate(GLOBAL, equal)["w"], FedAvg().aggregate(GLOBAL, equal)["w"]
    )

    # Privacy delta scale matches the harmonic tau_eff.
    alphas = {"a": p_a, "b": p_b}
    assert strategy.privacy_delta_scale(updates, alphas) == pytest.approx(1.0 / (raw_a + raw_b))


def test_harmonic_step_normalization_config_validation():
    config = RunConfig.model_validate(
        _config_dict({"name": "fednova", "step_normalization": "harmonic"})
    )
    strategy = config.build_strategy()
    assert isinstance(strategy, FedNova) and strategy.step_normalization == "harmonic"

    with pytest.raises(ValidationError, match="step_normalization"):
        RunConfig.model_validate(_config_dict({"name": "fedavg", "step_normalization": "harmonic"}))


def test_logit_adjustment_config_validation():
    raw = _config_dict({"name": "fedavg"})
    raw["client"]["logit_adjustment_tau"] = 0.8
    config = RunConfig.model_validate(raw)
    assert round_config(config)["logit_adjustment_tau"] == 0.8

    # Mutually exclusive with class_weights to prevent double reweighting.
    both = _config_dict({"name": "fedavg"})
    both["client"]["class_weights"] = [1.0, 5.0]
    both["client"]["logit_adjustment_tau"] = 0.8
    with pytest.raises(ValidationError, match="logit_adjustment_tau"):
        RunConfig.model_validate(both)
