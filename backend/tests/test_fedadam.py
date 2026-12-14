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
from cfl.core.privacy import quantize_state_dict
from cfl.core.secagg import KeyPair, apply_masks, generate_self_mask_seed, round_context
from cfl.core.serialization import bytes_to_state_dict, sha256, state_dict_to_bytes
from cfl.core.strategy import ClientUpdate, FedAdam, build_strategy
from cfl.simulation.runner import run_simulation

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


def test_fedadam_with_privacy_is_a_valid_config():
    privacy = {"enabled": True, "secagg_enabled": True}
    config = RunConfig.model_validate(_config_dict({"name": "fedadam", "server_lr": 0.01}, privacy))
    assert config.strategy.name == "fedadam" and config.privacy.secagg_enabled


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


# --- with the privacy extension ----------------------------------------------------------


def test_delta_step_is_the_same_step_as_from_client_models():
    """The privacy path hands FedAdam the averaged delta instead of the client models; given
    the same delta it must take exactly the same step."""
    strategy = FedAdam(server_lr=0.05)
    w0 = {"w": torch.tensor([0.2, -0.1]), "b": torch.tensor([0.0])}
    updates = [
        ClientUpdate("a", {"w": torch.tensor([0.5, 0.3]), "b": torch.tensor([0.1])}, 30),
        ClientUpdate("b", {"w": torch.tensor([0.1, -0.4]), "b": torch.tensor([-0.2])}, 10),
    ]
    from_models, state = strategy.aggregate_with_state(w0, updates, {})
    average = {k: sum(u.weights[k] * u.num_samples for u in updates) / 40 for k in w0}
    delta = {k: average[k].double() - w0[k].double() for k in w0}
    from_delta, state_delta = strategy.apply_delta_with_state(w0, delta, {})
    for k in w0:
        assert torch.equal(from_models[k], from_delta[k])
        assert torch.equal(state[f"m.{k}"], state_delta[f"m.{k}"])


def test_stateless_strategies_add_the_privacy_delta():
    w = {"w": torch.tensor([1.0, 2.0])}
    new, state = build_strategy("fedavg").apply_delta_with_state(
        w, {"w": torch.tensor([0.5, -0.5])}, {}
    )
    assert torch.equal(new["w"], torch.tensor([1.5, 1.5])) and state == {}


def _privacy_round(r: Round, deltas: dict[str, dict], secagg: bool) -> RoundInput:
    """Clients upload deltas instead of models, as with privacy.enabled; with SecAgg+ they are
    quantized and masked so that only their sum can be recovered."""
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
        r.upload(cid, data=state_dict_to_bytes(payload))
    base = r.input()
    extra = {"secagg_self_seeds": seeds, "secagg_surviving_public_keys": public} if secagg else {}
    return RoundInput(**{**base.__dict__, "privacy_delta": True, "secagg_enabled": secagg, **extra})


@pytest.mark.parametrize("secagg", [False, True], ids=["dp_only", "secagg"])
def test_privacy_round_applies_an_adam_step_to_the_summed_delta(secagg):
    r = Round()
    g0 = bytes_to_state_dict(r.store.get(r.input_key))
    # Trust-weighted deltas of two clients (alpha 0.5 each), as the privacy pipeline uploads.
    deltas = {
        "a": {k: torch.full_like(v, 0.02) for k, v in g0.items()},
        "b": {k: torch.full_like(v, -0.01) for k, v in g0.items()},
    }
    strategy = FedAdam(server_lr=0.01)
    result = _aggregator(r.store, strategy=strategy).aggregate(_privacy_round(r, deltas, secagg))
    assert result.state is RoundState.DONE

    total = {k: (deltas["a"][k] + deltas["b"][k]).double() for k in g0}
    expected, expected_state = strategy.apply_delta_with_state(g0, total, {})
    out = bytes_to_state_dict(r.store.get(result.output_key))
    state = bytes_to_state_dict(r.store.get(server_state_key(RUN, 1)))
    for k in g0:
        torch.testing.assert_close(out[k], expected[k], atol=1e-6, rtol=1e-5)
        torch.testing.assert_close(state[f"m.{k}"], expected_state[f"m.{k}"], atol=1e-7, rtol=1e-5)
    # Not the plain sum the stateless strategies would add.
    assert not torch.allclose(out["fc1.weight"], g0["fc1.weight"] + total["fc1.weight"].float())


def test_fedadam_run_with_secagg_and_dp_completes(repo_root):
    config = RunConfig.model_validate(
        _config_dict(
            {"name": "fedadam", "server_lr": 0.01},
            {"enabled": True, "clip_norm": 2.0, "base_noise_std": 0.005, "secagg_enabled": True},
        )
    )
    result = run_simulation(config, repo_root=repo_root)
    assert result.run.status is RunStatus.COMPLETED and result.run.model_version == 3
    for version in (1, 2, 3):
        assert result.models.exists(server_state_key(result.run.run_id, version))
    assert sorted(result.verified_by) == CLIENTS
