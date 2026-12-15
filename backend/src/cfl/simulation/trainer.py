"""Reference local training for simulated clients.

The real client implementations (tabular and text) are owned by the client teams and implement
TaskSpec; this is the minimal behaviour they must match so the simulation can run end to end:
the round config keys from Coordinator.round_config, class-weighted cross-entropy, and the
FedProx proximal term when `proximal_mu` > 0.

The proximal term (mu / 2) * ||w - w_global||^2 is applied as its own gradient step after each
Adam step, w <- w - lr * mu * (w - w_global), instead of being backpropagated with the loss
(train_loss still reports it). Through Adam, its gradient would be rescaled per parameter like
any other: rows of the text model's embedding that a batch does not use then take full-size
steps driven by the tiny proximal gradient alone, and F1 fell with growing mu (0.87 with FedAvg,
0.72 at mu = 0.1, 0.47 at mu = 1 on the SMS data). Applied after the step, the term keeps its
intended size, like decoupled weight decay in AdamW.
"""

from __future__ import annotations

import torch

from cfl.core.contract import StateDict
from cfl.core.evaluation import classification_metrics
from cfl.core.strategy import logit_adjustment_offset, proximal_step, proximal_term


def train_local(
    model: torch.nn.Module,
    inputs: torch.Tensor,
    labels: torch.Tensor,
    config: dict,
    global_weights: StateDict | None = None,
    seed: int = 0,
) -> dict[str, float]:
    mu = float(config.get("proximal_mu") or 0.0)
    if mu > 0 and global_weights is None:
        raise ValueError("FedProx needs the global weights")
    logit_tau = float(config.get("logit_adjustment_tau") or 0.0)
    logit_offset = logit_adjustment_offset(labels, logit_tau) if logit_tau > 0 else None
    class_weights = None if logit_offset is not None else config.get("class_weights")
    loss_fn = torch.nn.CrossEntropyLoss(
        weight=torch.tensor(class_weights, dtype=torch.float32) if class_weights else None
    )
    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=config["learning_rate"],
        weight_decay=config.get("weight_decay", 0.0),
    )
    generator = torch.Generator().manual_seed(seed)

    model.train()
    total, batches = 0.0, 0
    with torch.random.fork_rng(devices=[]):  # dropout masks are reproducible per seed too
        torch.manual_seed(seed)
        for _ in range(config["local_epochs"]):
            order = torch.randperm(len(labels), generator=generator)
            for batch in torch.split(order, config["batch_size"]):
                optimizer.zero_grad()
                logits = model(inputs[batch])
                if logit_offset is not None:
                    logits = logits + logit_offset.to(logits.device)
                loss = loss_fn(logits, labels[batch])
                reported = loss.item()
                if mu > 0:  # train_loss includes the proximal term (api-spec.md, section 7)
                    with torch.no_grad():
                        reported += proximal_term(model, global_weights, mu).item()
                loss.backward()
                optimizer.step()
                if mu > 0:
                    proximal_step(model, global_weights, mu * config["learning_rate"])
                total += reported
                batches += 1
    return {"train_loss": total / max(batches, 1)}


def evaluate(model: torch.nn.Module, inputs: torch.Tensor, labels: torch.Tensor) -> dict:
    model.eval()
    with torch.no_grad():
        return classification_metrics(model(inputs), labels)
