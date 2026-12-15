"""Aggregation strategies (FedAvg, FedProx, FedAdam, FedNova, FedMedian) and dynamic trust
weighting.

FedAdam keeps server optimizer state between rounds. `aggregate_with_state` takes the state
written after the previous round and returns the new weights and the new state; the
coordinator stores the state next to each global model version, so a rerun of a round reads
the same state and writes the same output.

The privacy extension adds two capabilities:
- **Delta-based aggregation:** when SecAgg is active the server receives masked
  *deltas* (Δw_i, already trust-weighted by α_i on the client side), so aggregation
  becomes ``w^{t+1} = w^t + Σ ŵ_i`` instead of a weighted average of full weights.
- **Metadata-based dynamic trust weights (α_i^t):** computed from behavioural
  signals only (participation rate, on-time delivery, sample-count consistency,
  validation-metric stability), never from the raw weights, so SecAgg blindness is
  preserved.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Literal

import torch

from cfl.core.privacy import local_steps

StateDict = dict[str, torch.Tensor]


@dataclass(frozen=True)
class ClientUpdate:
    client_id: str
    weights: StateDict
    num_samples: int


class Strategy(ABC):
    """Server-side aggregation plus the config each client receives for local training."""

    name: str
    # True when the strategy carries state from one round to the next (see FedAdam).
    has_server_state: bool = False

    @abstractmethod
    def aggregate(self, global_weights: StateDict, updates: list[ClientUpdate]) -> StateDict: ...

    def aggregate_with_state(
        self, global_weights: StateDict, updates: list[ClientUpdate], state: StateDict
    ) -> tuple[StateDict, StateDict]:
        """Aggregate with the server state of the previous round (empty in the first round);
        return the new global weights and the state to keep for the next round."""
        return self.aggregate(global_weights, updates), state

    def apply_delta_with_state(
        self, global_weights: StateDict, delta: StateDict, state: StateDict
    ) -> tuple[StateDict, StateDict]:
        """Privacy extension: the server only sees the summed, trust-weighted client delta
        (already an average, since the trust weights sum to 1). By default it is added to the
        global model; a strategy with server state turns it into its own step."""
        return delta_sum(global_weights, [delta]), state

    def privacy_delta_scale(
        self, updates: list[ClientUpdate], trust_weights: dict[str, float] | None
    ) -> float:
        """Privacy extension: factor the summed client delta is multiplied by before it is
        applied. 1.0 except for FedNova, whose clients send step-normalized deltas."""
        return 1.0

    def client_config(self) -> dict:
        return {}


def weighted_average(updates: list[ClientUpdate]) -> StateDict:
    if not updates:
        raise ValueError("cannot aggregate an empty list of updates")
    total = sum(u.num_samples for u in updates)
    if total <= 0:
        raise ValueError("total number of samples must be positive")

    keys = updates[0].weights.keys()
    for u in updates[1:]:
        if u.weights.keys() != keys:
            raise ValueError(f"update from {u.client_id} has mismatching parameter names")

    result: StateDict = {}
    for key in keys:
        acc = torch.zeros_like(updates[0].weights[key], dtype=torch.float64)
        for u in updates:
            acc += u.weights[key].to(torch.float64) * (u.num_samples / total)
        result[key] = acc.to(updates[0].weights[key].dtype)
    return result


def delta_sum(global_weights: StateDict, deltas: list[StateDict]) -> StateDict:
    """SecAgg-compatible aggregation: w^{t+1} = w^t + Σ Δw̃_i.

    Each delta is assumed to be **already trust-weighted** (α_i × Δw_i') on the client
    side before masking, so the server just adds the dequantized/unmasked sum to the
    current global model.
    """
    if not deltas:
        raise ValueError("cannot aggregate an empty list of deltas")

    result: StateDict = {}
    for key in global_weights:
        acc = global_weights[key].to(torch.float64).clone()
        for d in deltas:
            acc += d[key].to(torch.float64)
        result[key] = acc.to(global_weights[key].dtype)
    return result


class FedAvg(Strategy):
    name = "fedavg"

    def aggregate(self, global_weights: StateDict, updates: list[ClientUpdate]) -> StateDict:
        return weighted_average(updates)


class FedProx(Strategy):
    """Same server-side aggregation as FedAvg; clients add a proximal term with coefficient mu."""

    name = "fedprox"

    def __init__(self, mu: float = 0.01):
        if mu < 0:
            raise ValueError("mu must be non-negative")
        self.mu = mu

    def aggregate(self, global_weights: StateDict, updates: list[ClientUpdate]) -> StateDict:
        return weighted_average(updates)

    def client_config(self) -> dict:
        return {"proximal_mu": self.mu}


class FedAdam(Strategy):
    """FedAdam (Reddi et al., "Adaptive Federated Optimization", ICLR 2021, Algorithm 2).

    Clients train exactly as in FedAvg. The server takes the sample-weighted average of the
    client models, uses its difference to the current global model as a pseudo-gradient and
    applies one Adam step to the global model:

        delta  = weighted_average(updates) - w
        m      = beta1 * m + (1 - beta1) * delta
        v      = beta2 * v + (1 - beta2) * delta^2
        w_next = w + server_lr * m / (sqrt(v) + tau)

    m and v start at zero and, as in the paper, there is no bias correction. tau keeps the
    step finite for parameters whose delta has been zero so far. Only floating-point tensors
    are optimized; any other tensor (e.g. an integer buffer) takes the plain weighted average.
    The state holds `m.<name>` and `v.<name>` for every optimized tensor, in float32.
    """

    name = "fedadam"
    has_server_state = True

    def __init__(
        self,
        server_lr: float = 0.01,
        beta1: float = 0.9,
        beta2: float = 0.99,
        tau: float = 1e-3,
    ):
        if server_lr <= 0:
            raise ValueError("server_lr must be positive")
        if not 0 <= beta1 < 1 or not 0 <= beta2 < 1:
            raise ValueError("beta1 and beta2 must be in [0, 1)")
        if tau <= 0:
            raise ValueError("tau must be positive")
        self.server_lr = server_lr
        self.beta1 = beta1
        self.beta2 = beta2
        self.tau = tau

    def aggregate(self, global_weights: StateDict, updates: list[ClientUpdate]) -> StateDict:
        return self.aggregate_with_state(global_weights, updates, {})[0]

    def aggregate_with_state(
        self, global_weights: StateDict, updates: list[ClientUpdate], state: StateDict
    ) -> tuple[StateDict, StateDict]:
        average = weighted_average(updates)
        if average.keys() != global_weights.keys():
            raise ValueError("updates do not match the global model's parameter names")
        delta = {
            k: average[k].to(torch.float64) - w.to(torch.float64)
            for k, w in global_weights.items()
            if w.is_floating_point()
        }
        new_weights, new_state = self.apply_delta_with_state(global_weights, delta, state)
        for key, w in global_weights.items():
            if not w.is_floating_point():
                new_weights[key] = average[key]
        return new_weights, new_state

    def apply_delta_with_state(
        self, global_weights: StateDict, delta: StateDict, state: StateDict
    ) -> tuple[StateDict, StateDict]:
        """One Adam step with `delta` as the pseudo-gradient. Used directly by the privacy
        extension, whose server sees only the summed client delta. A non-floating-point
        tensor takes w + delta (or stays as it is when the delta has no entry for it)."""
        optimized = [k for k, t in global_weights.items() if t.is_floating_point()]
        if not set(optimized) <= delta.keys():
            raise ValueError("delta does not match the global model's parameter names")
        if state:
            expected = {f"{p}.{k}" for k in optimized for p in ("m", "v")}
            if state.keys() != expected:
                raise ValueError("FedAdam state does not match the global model")

        new_weights: StateDict = {}
        new_state: StateDict = {}
        for key, w in global_weights.items():
            if key not in optimized:
                new_weights[key] = (w + delta[key]).to(w.dtype) if key in delta else w
                continue
            w64 = w.to(torch.float64)
            d = delta[key].to(torch.float64)
            if state:
                m = state[f"m.{key}"].to(torch.float64)
                v = state[f"v.{key}"].to(torch.float64)
                if m.shape != w.shape or v.shape != w.shape:
                    raise ValueError(f"FedAdam state for {key} has the wrong shape")
            else:
                m = torch.zeros_like(w64)
                v = torch.zeros_like(w64)
            m = self.beta1 * m + (1 - self.beta1) * d
            v = self.beta2 * v + (1 - self.beta2) * d * d
            step = self.server_lr * m / (v.sqrt() + self.tau)
            new_weights[key] = (w64 + step).to(w.dtype)
            new_state[f"m.{key}"] = m.to(torch.float32)
            new_state[f"v.{key}"] = v.to(torch.float32)
        return new_weights, new_state


class FedNova(Strategy):
    """FedNova (Wang et al., "Tackling the Objective Inconsistency Problem in Heterogeneous
    Federated Optimization", NeurIPS 2020), vanilla form.

    A client with more data runs more local steps per round, so in FedAvg its update is larger
    and pulls the global model toward its own objective. FedNova divides each client's update
    by its number of local steps tau_i, averages these normalized updates with the sample
    weights p_i, and rescales the result by the effective step count tau_eff = sum(p_i * tau_i):

        tau_i  = local_epochs * ceil(n_i / batch_size)
        w_next = w + tau_eff * sum(p_i * (w_i - w) / tau_i)

    tau_i is derived from the round config every client receives and from the sample count it
    reports. With the privacy extension the server only sees the sum of the client deltas, so
    each client divides its own delta by tau_i (`normalize_delta_by_steps` in the round config)
    and the server multiplies the sum by tau_eff (`privacy_delta_scale`). When every client runs
    the same number of steps (equal partitions), FedNova gives the same model as FedAvg.
    Non-float tensors (counters) take the sample-weighted average, as in FedAvg.
    """

    name = "fednova"

    def __init__(
        self,
        local_epochs: int = 1,
        batch_size: int = 64,
        step_normalization: Literal["arithmetic", "harmonic"] = "arithmetic",
    ):
        if local_epochs < 1:
            raise ValueError("local_epochs must be at least 1")
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        if step_normalization not in ("arithmetic", "harmonic"):
            raise ValueError("step_normalization must be 'arithmetic' or 'harmonic'")
        self.local_epochs = local_epochs
        self.batch_size = batch_size
        self.step_normalization = step_normalization

    def local_steps(self, num_samples: int) -> int:
        return local_steps(num_samples, self.local_epochs, self.batch_size)

    def _effective_steps(self, weights: list[float], steps: list[int]) -> float:
        """Effective step count tau_eff.

        - 'arithmetic' (vanilla Wang et al., 2020): sum(w_i * tau_i). Under extreme step-count
          skew with Adam, the combined weight sum(tau_eff * w_i / tau_i) can exceed 2.0 and
          cause period-2 oscillation.
        - 'harmonic': 1 / sum(w_i / tau_i). Guarantees sum(tau_eff * w_i / tau_i) == 1.0
          (a convex combination of client updates) while still matching FedAvg when all
          clients take the same number of steps.
        """
        if self.step_normalization == "harmonic":
            return 1.0 / sum(w / t for w, t in zip(weights, steps, strict=True))
        return sum(w * t for w, t in zip(weights, steps, strict=True))

    def client_config(self) -> dict:
        # Only read with the privacy extension (cfl.core.privacy.normalize_by_local_steps).
        return {"normalize_delta_by_steps": True}

    def privacy_delta_scale(
        self, updates: list[ClientUpdate], trust_weights: dict[str, float] | None
    ) -> float:
        """With privacy on, the server sees only sum(alpha_i * delta_i / tau_i), each client
        having divided its own delta by its step count; the trust weights alpha_i take the
        place of p_i. Return tau_eff over the clients in the sum, with the alpha_i renormalized
        to 1 as the aggregator does for the deltas."""
        if not updates:
            raise ValueError("cannot aggregate an empty list of updates")
        if trust_weights is None:
            raise ValueError("FedNova with the privacy extension needs the trust weights")
        missing = [u.client_id for u in updates if u.client_id not in trust_weights]
        if missing:
            raise ValueError(f"no trust weight for {missing}")
        alphas = [trust_weights[u.client_id] for u in updates]
        total = sum(alphas)
        if total <= 0:
            raise ValueError("trust weights must sum to a positive value")
        shares = [a / total for a in alphas]
        steps = [self.local_steps(u.num_samples) for u in updates]
        return self._effective_steps(shares, steps)

    def aggregate(self, global_weights: StateDict, updates: list[ClientUpdate]) -> StateDict:
        average = weighted_average(updates)  # also checks counts and parameter names
        if average.keys() != global_weights.keys():
            raise ValueError("client updates do not match the global model's parameters")
        total = sum(u.num_samples for u in updates)
        shares = [u.num_samples / total for u in updates]
        steps = [self.local_steps(u.num_samples) for u in updates]
        tau_eff = self._effective_steps(shares, steps)

        result: StateDict = {}
        for key, w in global_weights.items():
            if not w.is_floating_point():
                result[key] = average[key]
                continue
            w64 = w.to(torch.float64)
            acc = w64.clone()
            for u, p, t in zip(updates, shares, steps, strict=True):
                acc += (tau_eff * p / t) * (u.weights[key].to(torch.float64) - w64)
            result[key] = acc.to(w.dtype)
        return result


class FedMedian(Strategy):
    """Coordinate-wise median (Yin et al., "Byzantine-Robust Distributed Learning: Towards
    Optimal Statistical Rates", ICML 2018).

    Clients train exactly as in FedAvg. For every single parameter the server takes the median
    of the client values, so a minority of clients sending arbitrarily wrong values cannot move
    it outside the range of the other clients' values. With an even number of clients it is the
    mean of the two middle values.

    Every client counts once, whatever its sample count: a weight taken from the reported
    `num_samples` would let a client that overstates it dominate the result. Non-float tensors
    (counters) take the sample-weighted average, as in FedAvg.
    """

    name = "fedmedian"

    def aggregate(self, global_weights: StateDict, updates: list[ClientUpdate]) -> StateDict:
        average = weighted_average(updates)  # also checks counts and parameter names
        if average.keys() != global_weights.keys():
            raise ValueError("client updates do not match the global model's parameters")
        n = len(updates)
        result: StateDict = {}
        for key, w in global_weights.items():
            if not w.is_floating_point():
                result[key] = average[key]
                continue
            values = torch.stack([u.weights[key].to(torch.float64) for u in updates])
            ordered = values.sort(dim=0).values
            # the same element twice when n is odd
            result[key] = ((ordered[(n - 1) // 2] + ordered[n // 2]) / 2).to(w.dtype)
        return result


def proximal_term(model: torch.nn.Module, global_weights: StateDict, mu: float) -> torch.Tensor:
    """(mu / 2) * ||w - w_global||^2, added to the client's local loss in FedProx."""
    term = torch.zeros((), device=next(model.parameters()).device)
    for name, param in model.named_parameters():
        term = term + torch.sum((param - global_weights[name].to(param.device)) ** 2)
    return 0.5 * mu * term


def proximal_step(model: torch.nn.Module, global_weights: StateDict, step: float) -> None:
    """One plain gradient step on the FedProx term, w <- w - step * (w - w_global), with
    step = learning_rate * mu. Local training applies it after each optimizer step instead of
    adding proximal_term to the loss: through Adam, the term's gradient would be rescaled per
    parameter, and embedding rows a batch does not use would take full-size steps driven by
    the proximal gradient alone (see cfl.simulation.trainer)."""
    with torch.no_grad():
        for name, param in model.named_parameters():
            param.sub_(step * (param - global_weights[name].to(param.device)))


def logit_adjustment_offset(
    labels: torch.Tensor, tau: float, num_classes: int = 2, smoothing: float = 1.0
) -> torch.Tensor:
    """Local logit calibration offset (Menon et al., ICLR 2021 / FedLC, ICML 2022):
    tau * log((n_c + smoothing) / (N + num_classes * smoothing)), computed strictly from a
    client's own training labels so no label counts ever leave the client."""
    counts = torch.bincount(labels.long(), minlength=num_classes).to(torch.float32)
    prior = (counts + smoothing) / (counts.sum() + num_classes * smoothing)
    return tau * torch.log(prior)


def build_strategy(name: str, **kwargs) -> Strategy:
    strategies = {
        "fedavg": FedAvg,
        "fedprox": FedProx,
        "fedadam": FedAdam,
        "fednova": FedNova,
        "fedmedian": FedMedian,
    }
    if name not in strategies:
        raise ValueError(f"unknown strategy {name!r}; expected one of {sorted(strategies)}")
    return strategies[name](**kwargs)


# ---------------------------------------------------------------------------
# Dynamic trust weighting (metadata-based, SecAgg-blind)
# ---------------------------------------------------------------------------


@dataclass
class ClientStats:
    """Behavioural statistics the coordinator keeps per client across rounds.

    **None** of these require seeing the actual model weights — SecAgg blindness is
    preserved.
    """

    client_id: str
    rounds_participated: int = 0  # rounds where the client delivered an update
    rounds_selected: int = 0  # rounds where the client was selected
    on_time_deliveries: int = 0  # updates delivered before the deadline
    total_num_samples: int = 0  # sum of reported num_samples over all rounds
    val_metrics: list[float] = field(default_factory=list)  # client-reported val loss history


def compute_dynamic_trust_weights(
    client_stats: list[ClientStats],
    max_num_samples: int | None = None,
) -> dict[str, float]:
    """Compute normalised trust weights α_i^t from metadata only.

    Signals used (each in [0, 1]):
    - **Participation rate** = rounds_participated / rounds_selected
    - **On-time ratio** = on_time_deliveries / rounds_participated
    - **Sample-count consistency** = min(1, total_samples / (rounds × max_num_samples))
      (penalises clients that report implausibly many samples)
    - **Validation stability** = 1 − normalised std-dev of recent val metrics
      (erratic metrics suggest poisoning or extreme non-IID)

    The raw score is the product of the signals; the final α_i^t is the softmax
    normalisation so that Σ α_i = 1.
    """
    if not client_stats:
        raise ValueError("need at least one client")

    raw_scores: dict[str, float] = {}
    for cs in client_stats:
        # Neutral prior (1.0) for brand-new clients with no prior round history.
        p_rate = 1.0 if cs.rounds_selected == 0 else cs.rounds_participated / cs.rounds_selected

        # On-time ratio
        ot_rate = (
            1.0 if cs.rounds_participated == 0 else cs.on_time_deliveries / cs.rounds_participated
        )

        # Sample-count consistency (1.0 when within expected range)
        if max_num_samples and cs.rounds_participated > 0:
            expected = max_num_samples * cs.rounds_participated
            sc_rate = min(1.0, cs.total_num_samples / expected)
        else:
            sc_rate = 1.0

        # Validation stability (1.0 when perfectly stable)
        if len(cs.val_metrics) >= 2:
            mean = sum(cs.val_metrics) / len(cs.val_metrics)
            if mean != 0:
                std = (sum((v - mean) ** 2 for v in cs.val_metrics) / len(cs.val_metrics)) ** 0.5
                val_stab = max(0.0, 1.0 - std / abs(mean))
            else:
                val_stab = 1.0
        else:
            val_stab = 1.0  # not enough data to judge; assume good

        # Small positive floor so selected clients always satisfy 0 < alpha <= 1.
        raw_scores[cs.client_id] = max(1e-3, p_rate * ot_rate * sc_rate * val_stab)

    # Softmax-style normalisation to Σ = 1.
    total = sum(raw_scores.values())
    if total <= 0:
        # Fallback: uniform weights.
        n = len(raw_scores)
        return {cid: 1.0 / n for cid in raw_scores}
    return {cid: score / total for cid, score in raw_scores.items()}
