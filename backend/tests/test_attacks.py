"""Malicious simulation clients: what each attack changes, and how FedAvg and FedMedian cope."""

from __future__ import annotations

from pathlib import Path

import pytest
import torch
from test_fednova import _config_dict, _repo

from cfl.coordinator.config import RunConfig
from cfl.coordinator.state_store import RunStatus
from cfl.core.serialization import bytes_to_state_dict
from cfl.simulation.attacks import Attack, PoisonedClient
from cfl.simulation.client import SimulatedClient
from cfl.simulation.runner import run_simulation
from cfl.tasks.registry import get_task

LOCAL = {"w": torch.tensor([3.0, -1.0]), "count": torch.tensor([7])}
GLOBAL = {"w": torch.tensor([1.0, 1.0]), "count": torch.tensor([2])}


def _client(root: Path, attack: Attack | None) -> SimulatedClient:
    partition = root / "data" / "text" / "partitions" / "sms_spam" / "client_0"
    args = ("client_0", None, get_task("text"), partition, 42)
    return PoisonedClient(*args, attack) if attack else SimulatedClient(*args)


def _final_model(root: Path, strategy: str, attackers: dict[str, Attack] | None = None):
    config = RunConfig.model_validate(_config_dict({"name": strategy}))
    result = run_simulation(config, repo_root=root, attackers=attackers)
    assert result.run.status is RunStatus.COMPLETED
    version = result.run.model_version
    return bytes_to_state_dict(
        result.models.get(f"{result.run.run_id}/global_model_v{version}.safetensors")
    )


def _distance(a: dict[str, torch.Tensor], b: dict[str, torch.Tensor]) -> float:
    return sum(float((a[k] - b[k]).pow(2).sum()) for k in a) ** 0.5


@pytest.mark.parametrize(
    "kwargs",
    [{"kind": "other"}, {"kind": "sign_flip", "scale": 0}, {"kind": "sign_flip", "scale": -1}],
)
def test_invalid_attacks_are_refused(kwargs):
    with pytest.raises(ValueError):
        Attack(**kwargs)


def test_label_flip_swaps_the_training_labels_only(tmp_path):
    root = _repo(tmp_path, [16, 16, 16, 16])
    honest, poisoned = _client(root, None), _client(root, Attack("label_flip"))
    assert torch.equal(poisoned.train_data[1], 1 - honest.train_data[1])
    assert torch.equal(poisoned.train_data[0], honest.train_data[0])
    assert torch.equal(poisoned.val_data[1], honest.val_data[1])


def test_sign_flip_reverses_and_scales_the_local_change(tmp_path):
    client = _client(_repo(tmp_path, [16, 16, 16, 16]), Attack("sign_flip", scale=5))
    sent = client._trained_weights(None, LOCAL, GLOBAL)
    assert torch.equal(sent["w"], torch.tensor([-9.0, 11.0]))  # global - 5 * (local - global)
    assert torch.equal(sent["count"], LOCAL["count"])  # counters are left alone


def test_an_honest_client_and_a_label_flipper_upload_what_they_trained(tmp_path):
    root = _repo(tmp_path, [16, 16, 16, 16])
    for attack in (None, Attack("label_flip")):
        assert _client(root, attack)._trained_weights(None, LOCAL, GLOBAL) is LOCAL


def test_unknown_attacker_ids_are_refused(tmp_path):
    config = RunConfig.model_validate(_config_dict({"name": "fedavg"}))
    with pytest.raises(ValueError, match="client_9"):
        run_simulation(config, repo_root=tmp_path, attackers={"client_9": Attack("label_flip")})


def test_a_sign_flipping_client_moves_fedavg_much_more_than_fedmedian(tmp_path):
    root = _repo(tmp_path, [16, 16, 16, 16])
    attackers = {"client_3": Attack("sign_flip", scale=10)}
    moved = {
        strategy: _distance(_final_model(root, strategy), _final_model(root, strategy, attackers))
        for strategy in ("fedavg", "fedmedian")
    }
    assert moved["fedmedian"] < moved["fedavg"] / 3
