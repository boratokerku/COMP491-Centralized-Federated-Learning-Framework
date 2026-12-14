"""Malicious clients for simulation runs, to measure how much one bad site can hurt the global
model under each aggregation strategy.

Both attacks send well-formed updates, with the right parameter names and shapes, so the
contract checks cannot tell them apart by their format:

    label_flip   data poisoning: the site trains on flipped labels (0 and 1 swapped)
    sign_flip    model poisoning: the site trains honestly, then sends
                 w_global - scale * (w_local - w_global), the opposite of what it learned
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import torch

from cfl.core.transport import Transport
from cfl.protocol.messages import TaskAssignment
from cfl.simulation.client import SimulatedClient
from cfl.tasks.registry import TaskDefinition


@dataclass(frozen=True)
class Attack:
    kind: Literal["label_flip", "sign_flip"]
    scale: float = 1.0  # sign_flip only

    def __post_init__(self):
        if self.kind not in ("label_flip", "sign_flip"):
            raise ValueError(f"unknown attack {self.kind!r}")
        if self.scale <= 0:
            raise ValueError("scale must be positive")


class PoisonedClient(SimulatedClient):
    """A SimulatedClient that follows the protocol but carries out one attack."""

    def __init__(
        self,
        client_id: str,
        transport: Transport,
        task: TaskDefinition,
        partition_dir: Path,
        seed: int,
        attack: Attack,
    ):
        super().__init__(client_id, transport, task, partition_dir, seed)
        self.attack = attack
        if attack.kind == "label_flip":
            inputs, labels = self.train_data
            self.train_data = (inputs, 1 - labels)

    def _trained_weights(
        self,
        task: TaskAssignment,
        local_weights: dict[str, torch.Tensor],
        global_weights: dict[str, torch.Tensor],
    ) -> dict[str, torch.Tensor]:
        if self.attack.kind != "sign_flip":
            return local_weights
        return {
            name: global_weights[name] - self.attack.scale * (weights - global_weights[name])
            if weights.is_floating_point()
            else weights
            for name, weights in local_weights.items()
        }
