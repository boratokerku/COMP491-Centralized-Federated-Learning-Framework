"""FedMedian: the coordinate-wise median step, the run config, an aggregation round and full
runs, against FedAvg."""

from __future__ import annotations

from itertools import permutations

import pytest
import torch
from pydantic import ValidationError
from test_aggregator import Round, _aggregator, _perturbed
from test_fednova import _config_dict, _final_model, _repo

from cfl.coordinator.config import RunConfig
from cfl.coordinator.coordinator import round_config
from cfl.coordinator.state import RoundState
from cfl.core.serialization import bytes_to_state_dict
from cfl.core.strategy import ClientUpdate, FedAvg, FedMedian, build_strategy

GLOBAL = {"w": torch.tensor([0.0, 1.0])}


def _update(cid: str, w: list[float], n: int = 10) -> ClientUpdate:
    return ClientUpdate(cid, {"w": torch.tensor(w)}, n)


# --- the aggregation step ---------------------------------------------------------------


def test_takes_the_median_of_every_parameter_separately():
    updates = [_update("a", [1.0, 9.0]), _update("b", [5.0, -2.0]), _update("c", [3.0, 4.0])]
    new = FedMedian().aggregate(GLOBAL, updates)
    # no single client has this model: each coordinate picks its own middle value
    assert torch.equal(new["w"], torch.tensor([3.0, 4.0]))
    assert new["w"].dtype == torch.float32


def test_even_number_of_clients_takes_the_mean_of_the_two_middle_values():
    updates = [_update(c, [v, -v]) for c, v in zip("abcd", [10.0, 1.0, 4.0, 2.0], strict=True)]
    new = FedMedian().aggregate(GLOBAL, updates)
    assert torch.equal(new["w"], torch.tensor([3.0, -3.0]))


def test_one_client_returns_its_own_model():
    new = FedMedian().aggregate(GLOBAL, [_update("a", [2.0, -7.0])])
    assert torch.equal(new["w"], torch.tensor([2.0, -7.0]))


def test_sample_counts_do_not_change_the_result():
    values = {"a": [1.0, 1.0], "b": [2.0, 2.0], "c": [9.0, 9.0]}
    equal = [_update(c, v, 10) for c, v in values.items()]
    inflated = [_update(c, v, 10**9 if c == "c" else 10) for c, v in values.items()]
    assert torch.equal(
        FedMedian().aggregate(GLOBAL, inflated)["w"], FedMedian().aggregate(GLOBAL, equal)["w"]
    )


def test_order_of_the_updates_does_not_matter():
    updates = [_update("a", [1.0, 9.0]), _update("b", [5.0, -2.0]), _update("c", [3.0, 4.0])]
    expected = FedMedian().aggregate(GLOBAL, updates)["w"]
    for order in permutations(updates):
        assert torch.equal(FedMedian().aggregate(GLOBAL, list(order))["w"], expected)


@pytest.mark.parametrize("bad", [1e9, -1e9, float("inf"), float("nan")])
def test_one_bad_client_cannot_move_the_model_outside_the_honest_range(bad):
    honest = [_update("a", [0.9, -1.1]), _update("b", [1.0, -1.0]), _update("c", [1.1, -0.9])]
    updates = [*honest, _update("evil", [bad, bad])]
    new = FedMedian().aggregate(GLOBAL, updates)["w"]
    values = torch.stack([u.weights["w"] for u in honest])
    assert torch.all(new >= values.min(dim=0).values)
    assert torch.all(new <= values.max(dim=0).values)
    # the same client drags the weighted average out of that range
    average = FedAvg().aggregate(GLOBAL, updates)["w"]
    assert not torch.all((average >= values.min(dim=0).values) & (average <= 1.1))


def test_non_float_tensors_take_the_sample_weighted_average():
    global_weights = {"w": torch.zeros(2), "count": torch.tensor([0])}
    updates = [
        ClientUpdate("a", {"w": torch.ones(2), "count": torch.tensor([2])}, 1),
        ClientUpdate("b", {"w": torch.ones(2), "count": torch.tensor([4])}, 1),
    ]
    new = FedMedian().aggregate(global_weights, updates)
    assert new["count"].dtype == torch.int64 and new["count"].item() == 3


def test_inputs_are_not_modified():
    updates = [_update("a", [3.0, 4.0]), _update("b", [1.0, 2.0]), _update("c", [2.0, 3.0])]
    before = [u.weights["w"].clone() for u in updates]
    FedMedian().aggregate(GLOBAL, updates)
    assert all(torch.equal(u.weights["w"], w) for u, w in zip(updates, before, strict=True))
    assert torch.equal(GLOBAL["w"], torch.tensor([0.0, 1.0]))


def test_updates_that_do_not_fit_the_global_model_are_refused():
    with pytest.raises(ValueError, match="empty"):
        FedMedian().aggregate(GLOBAL, [])
    with pytest.raises(ValueError, match="global model"):
        FedMedian().aggregate({"other": torch.zeros(2)}, [_update("a", [1.0, 1.0])])
    with pytest.raises(ValueError, match="mismatching"):
        FedMedian().aggregate(
            GLOBAL, [_update("a", [1.0, 1.0]), ClientUpdate("b", {"x": torch.zeros(2)}, 5)]
        )


def test_build_strategy_needs_no_settings():
    strategy = build_strategy("fedmedian")
    assert isinstance(strategy, FedMedian)
    assert strategy.client_config() == {}
    assert not strategy.has_server_state


# --- an aggregation round ---------------------------------------------------------------


def test_fedmedian_round_writes_the_median_model():
    r = Round()
    weights = [_perturbed(seed) for seed in (1, 2, 3)]
    for client_id, w, n in zip("abc", weights, [10, 100, 1000], strict=True):
        r.upload(client_id, w, num_samples=n)
    result = _aggregator(r.store, strategy=FedMedian()).aggregate(r.input())

    assert result.state is RoundState.DONE
    assert result.used == ["a", "b", "c"]
    out = bytes_to_state_dict(r.store.get(result.output_key))
    for key in weights[0]:
        expected = torch.stack([w[key] for w in weights]).median(dim=0).values
        assert torch.equal(out[key], expected)


# --- run config ---------------------------------------------------------------------------


def test_fedmedian_is_a_valid_config_and_clients_train_as_in_fedavg():
    config = RunConfig.model_validate(_config_dict({"name": "fedmedian"}))
    assert isinstance(config.build_strategy(), FedMedian)
    assert round_config(config)["strategy"] == "fedmedian"
    assert round_config(config)["proximal_mu"] == 0.0


@pytest.mark.parametrize("secagg", [False, True])
def test_fedmedian_with_the_privacy_extension_is_refused(secagg):
    privacy = {"enabled": True, "secagg_enabled": secagg}
    with pytest.raises(ValidationError, match="fedmedian cannot be used with privacy"):
        RunConfig.model_validate(_config_dict({"name": "fedmedian"}, privacy))


def test_privacy_switched_off_explicitly_is_accepted():
    config = RunConfig.model_validate(_config_dict({"name": "fedmedian"}, {"enabled": False}))
    assert config.strategy.name == "fedmedian"


@pytest.mark.parametrize(
    "strategy", [{"name": "fedmedian", "mu": 0.1}, {"name": "fedmedian", "server_lr": 0.01}]
)
def test_settings_of_other_strategies_are_refused(strategy):
    with pytest.raises(ValidationError):
        RunConfig.model_validate(_config_dict(strategy))


# --- full runs ----------------------------------------------------------------------------


def test_fedmedian_run_completes_and_differs_from_fedavg(tmp_path):
    repo_root = _repo(tmp_path, [8, 16, 40, 24])
    fedmedian = _final_model(repo_root, "fedmedian")
    fedavg = _final_model(repo_root, "fedavg")
    assert any(not torch.allclose(fedmedian[k], fedavg[k]) for k in fedavg)
