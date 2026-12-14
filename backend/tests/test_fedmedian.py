"""FedMedian: the coordinate-wise median step and an aggregation round, against FedAvg."""

from __future__ import annotations

from itertools import permutations

import pytest
import torch
from test_aggregator import Round, _aggregator, _perturbed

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
