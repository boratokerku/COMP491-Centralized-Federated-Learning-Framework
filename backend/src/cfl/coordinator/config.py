"""Run configuration: one YAML file defines a run completely (validated here), including all
seeds, so any reported result can be rerun. See backend/configs/sim_*.yaml."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from cfl.core.privacy import DEFAULT_BASE_SIGMA, DEFAULT_CLIP_NORM
from cfl.core.strategy import Strategy, build_strategy


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RunSection(_Strict):
    name: str = Field(min_length=1)
    seed: int
    mode: Literal["simulation", "distributed"]


class TaskSection(_Strict):
    name: Literal["tabular", "text"]
    data_dir: str  # holds partitions/<dataset>/test.csv, the server's held-out set
    num_clients: int = Field(ge=1)
    partition: Literal["iid", "label_skew"] = "iid"


_FEDADAM_FIELDS = ("server_lr", "beta1", "beta2", "tau")
_FEDNOVA_FIELDS = ("step_normalization",)
_OPTIONAL_STRATEGY_FIELDS = (*_FEDADAM_FIELDS, *_FEDNOVA_FIELDS)


class StrategySection(_Strict):
    name: Literal["fedavg", "fedprox", "fedadam", "fednova", "fedmedian"]
    mu: float | None = Field(default=None, ge=0)
    # FedAdam server optimizer (cfl.core.strategy.FedAdam); beta1, beta2 and tau default to
    # the values of Reddi et al. (2021) when left out.
    server_lr: float | None = Field(default=None, gt=0)
    beta1: float | None = Field(default=None, ge=0, lt=1)
    beta2: float | None = Field(default=None, ge=0, lt=1)
    tau: float | None = Field(default=None, gt=0)
    # FedNova step normalization ('arithmetic' = vanilla Wang et al.; 'harmonic' = convex weights).
    step_normalization: Literal["arithmetic", "harmonic"] | None = None

    @model_validator(mode="after")
    def _params_match_strategy(self) -> StrategySection:
        if self.name == "fedprox" and self.mu is None:
            raise ValueError("fedprox needs mu")
        if self.name != "fedprox" and self.mu is not None:
            raise ValueError("mu is only used by fedprox")
        if self.name == "fedadam" and self.server_lr is None:
            raise ValueError("fedadam needs server_lr")
        if self.name != "fedadam" and any(getattr(self, f) is not None for f in _FEDADAM_FIELDS):
            raise ValueError("server_lr, beta1, beta2 and tau are only used by fedadam")
        if self.name != "fednova" and self.step_normalization is not None:
            raise ValueError("step_normalization is only used by fednova")
        return self

    @model_serializer(mode="wrap")
    def _drop_unset_optional_fields(self, handler):
        # Keeps existing config fingerprints unchanged when optional strategy fields are unset.
        data = handler(self)
        return {
            k: v for k, v in data.items() if k not in _OPTIONAL_STRATEGY_FIELDS or v is not None
        }

    def strategy_kwargs(self) -> dict:
        """Keyword arguments for cfl.core.strategy.build_strategy."""
        names = ("mu", *_OPTIONAL_STRATEGY_FIELDS)
        return {n: getattr(self, n) for n in names if getattr(self, n) is not None}


class RoundsSection(_Strict):
    num_rounds: int = Field(ge=1)
    client_fraction: float = Field(gt=0, le=1)
    min_participants: int = Field(ge=1)
    round_deadline_s: float = Field(gt=0)
    # A round selects only eligible clients seen (task poll, upload, registration) within this
    # many seconds; null turns the liveness check off. Clients poll every few seconds.
    liveness_window_s: float | None = Field(default=30.0, gt=0)
    max_num_samples: int | None = Field(default=None, ge=1)  # per-client cap on reported samples


class ClientSection(_Strict):
    """Local training settings sent to every client in the round config."""

    local_epochs: int = Field(ge=1)
    batch_size: int = Field(ge=1)
    learning_rate: float = Field(gt=0)
    weight_decay: float = Field(default=0.0, ge=0)
    class_weights: list[float] | None = None  # fixed for the federation, never per client
    # Local logit calibration strength tau (FedLC / Menon et al.); computed from each client's
    # own training label prior so non-IID label skew does not shift global classifier bias.
    logit_adjustment_tau: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _two_classes(self) -> ClientSection:
        if self.class_weights is not None and (
            len(self.class_weights) != 2 or min(self.class_weights) <= 0
        ):
            raise ValueError("class_weights must be two positive numbers")
        if (
            self.class_weights is not None
            and self.logit_adjustment_tau is not None
            and self.logit_adjustment_tau > 0
        ):
            raise ValueError("use either class_weights or logit_adjustment_tau, not both")
        return self

    @model_serializer(mode="wrap")
    def _drop_unset_logit_tau(self, handler):
        data = handler(self)
        return {k: v for k, v in data.items() if k != "logit_adjustment_tau" or v is not None}


class PrivacySection(_Strict):
    """Optional privacy extension settings: gradient clipping, Local DP and SecAgg+."""

    enabled: bool = False
    clip_norm: float = Field(default=DEFAULT_CLIP_NORM, gt=0)  # C
    base_noise_std: float = Field(default=DEFAULT_BASE_SIGMA, ge=0)  # sigma_0
    secagg_enabled: bool = False
    min_recovery_ratio: float = Field(default=0.67, gt=0, le=1)  # k_t / N_t

    @model_validator(mode="after")
    def _secagg_requires_privacy(self) -> PrivacySection:
        if self.secagg_enabled and not self.enabled:
            raise ValueError("secagg_enabled requires privacy.enabled to be true")
        return self

    def recovery_threshold(self, num_participants: int) -> int:
        """Compute Shamir threshold k_t in [2, N_t] from min_recovery_ratio."""
        if num_participants < 2:
            raise ValueError(f"SecAgg requires at least 2 participants, got {num_participants}")
        k = math.ceil(self.min_recovery_ratio * num_participants)
        return max(2, min(num_participants, k))


class RunConfig(_Strict):
    run: RunSection
    task: TaskSection
    strategy: StrategySection
    rounds: RoundsSection
    client: ClientSection
    privacy: PrivacySection = Field(default_factory=PrivacySection)

    @model_validator(mode="after")
    def _participants_fit(self) -> RunConfig:
        if self.rounds.min_participants > self.task.num_clients:
            raise ValueError("min_participants cannot exceed task.num_clients")
        if (
            self.privacy.enabled
            and self.privacy.secagg_enabled
            and self.rounds.min_participants < 2
        ):
            raise ValueError("secagg_enabled requires rounds.min_participants >= 2")
        return self

    @model_validator(mode="after")
    def _fedmedian_without_privacy(self) -> RunConfig:
        # With the privacy extension the aggregator adds up the client deltas and never calls
        # the strategy's aggregate, so the run would silently not take a median.
        if self.strategy.name == "fedmedian" and self.privacy.enabled:
            raise ValueError(
                "fedmedian cannot be used with privacy.enabled: the server only adds up the "
                "clients' deltas and cannot take their median"
            )
        return self

    def build_strategy(self) -> Strategy:
        """The aggregation strategy of this run. FedNova also needs the local training
        settings, to count each client's local steps."""
        kwargs = self.strategy.strategy_kwargs()
        if self.strategy.name == "fednova":
            kwargs |= {
                "local_epochs": self.client.local_epochs,
                "batch_size": self.client.batch_size,
            }
        return build_strategy(self.strategy.name, **kwargs)

    def fingerprint(self) -> str:
        """SHA-256 of the canonical JSON, recorded with the run for reproducibility."""
        canonical = json.dumps(self.model_dump(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_run_config(path: str | Path) -> RunConfig:
    with open(path) as f:
        return RunConfig.model_validate(yaml.safe_load(f))
