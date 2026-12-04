"""Deliberately non-conforming bank clients, for the conformance demo and its tests.

Each class is a complete TaskSpec that a site could select with CFL_TASK_SPEC, and each one
makes a single plausible implementation mistake that the conformance check must reject before
training. None of them may be used for real training.

    class                            mistake                          rejection code
    SwappedColumnsBankTaskSpec       age and campaign swapped         reference_output_mismatch
    PdaysInMonthsBankTaskSpec        pdays in months instead of days  reference_output_mismatch
    SortedCategoriesBankTaskSpec     categories sorted alphabetically reference_output_mismatch
    NoSentinelBankTaskSpec           pdays=999 treated as 999 days    reference_output_mismatch
    WideHiddenBankTaskSpec           fc1 has 128 units instead of 64  model_shape_mismatch
    RenamedParamsBankTaskSpec        fc3 renamed to out               model_shape_mismatch
    TanhActivationBankTaskSpec       tanh instead of ReLU             forward_output_mismatch

Try one offline (from backend/):

    CFL_TASK=tabular CFL_TASK_SPEC=cfl.tasks.tabular.nonconforming:PdaysInMonthsBankTaskSpec \\
        python -m cfl.client conformance \\
        --manifest ../planning/examples/bank_marketing_manifest.json
"""

from __future__ import annotations

import torch
from torch import nn

from cfl.tasks.tabular.model import INPUT_DIM, NUM_CLASSES, BankMLP
from cfl.tasks.tabular.preprocessing import CategoricalFeature, output_feature_names
from cfl.tasks.tabular.spec import BankTaskSpec

DAYS_PER_MONTH = 30
WRONG_HIDDEN_DIM = 128


class SwappedColumnsBankTaskSpec(BankTaskSpec):
    """Reads the columns in its own order: the shapes still fit, but two inputs trade places."""

    def __init__(self) -> None:
        super().__init__()
        features = list(self.config.features)
        names = [f.name for f in features]
        age, campaign = names.index("age"), names.index("campaign")
        features[age], features[campaign] = features[campaign], features[age]
        self.config = self.config.model_copy(update={"features": features})


class PdaysInMonthsBankTaskSpec(BankTaskSpec):
    """The site stores pdays in months but scales it with the statistics for days."""

    def preprocess(self, raw: dict) -> list[float]:
        pdays = next(f for f in self.config.features if f.name == "pdays")
        if float(raw["pdays"]) != pdays.sentinel:
            raw = {**raw, "pdays": float(raw["pdays"]) / DAYS_PER_MONTH}
        return super().preprocess(raw)


class SortedCategoriesBankTaskSpec(BankTaskSpec):
    """Builds the one-hot columns in alphabetical order (what a fitted encoder would do)
    instead of the order fixed in the dataset config, e.g. for month and day_of_week."""

    def __init__(self) -> None:
        super().__init__()
        features = [
            f.model_copy(update={"categories": sorted(f.categories)})
            if isinstance(f, CategoricalFeature)
            else f
            for f in self.config.features
        ]
        self.config = self.config.model_copy(update={"features": features})


class NoSentinelBankTaskSpec(BankTaskSpec):
    """Does not know that pdays=999 means "not contacted before": it scales 999 as a number of
    days and leaves the indicator column at 0."""

    def preprocess(self, raw: dict) -> list[float]:
        row = super().preprocess(raw)
        names = output_feature_names(self.config)
        pdays = next(f for f in self.config.features if f.name == "pdays")
        row[names.index("pdays")] = (float(raw["pdays"]) - pdays.mean) / pdays.std
        row[names.index("pdays_is_sentinel")] = 0.0
        return row


class WideHiddenBankMLP(BankMLP):
    """bank_mlp with a wider first hidden layer, so its weights cannot be averaged."""

    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(INPUT_DIM, WRONG_HIDDEN_DIM)
        self.fc2 = nn.Linear(WRONG_HIDDEN_DIM, 32)


class WideHiddenBankTaskSpec(BankTaskSpec):
    def build_model(self) -> torch.nn.Module:
        return WideHiddenBankMLP()


class RenamedParamsBankMLP(nn.Module):
    """Same computation as bank_mlp, but the output layer is called `out`, so the state dict
    cannot be averaged with the other clients' (`fc3.weight`, `fc3.bias`)."""

    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(INPUT_DIM, 64)
        self.fc2 = nn.Linear(64, 32)
        self.out = nn.Linear(32, NUM_CLASSES)
        self.dropout = nn.Dropout(0.2)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.dropout(torch.relu(self.fc1(x)))
        x = torch.relu(self.fc2(x))
        return self.out(x)


class RenamedParamsBankTaskSpec(BankTaskSpec):
    def build_model(self) -> torch.nn.Module:
        return RenamedParamsBankMLP()


class TanhBankMLP(BankMLP):
    """Same parameter names and shapes as bank_mlp, different activation: only running the
    model on the reference inputs can tell them apart."""

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.dropout(torch.tanh(self.fc1(x)))
        x = torch.tanh(self.fc2(x))
        return self.fc3(x)


class TanhActivationBankTaskSpec(BankTaskSpec):
    def build_model(self) -> torch.nn.Module:
        return TanhBankMLP()


VARIANTS: dict[str, tuple[type[BankTaskSpec], str]] = {
    "swapped_columns": (SwappedColumnsBankTaskSpec, "reference_output_mismatch"),
    "pdays_in_months": (PdaysInMonthsBankTaskSpec, "reference_output_mismatch"),
    "sorted_categories": (SortedCategoriesBankTaskSpec, "reference_output_mismatch"),
    "no_sentinel": (NoSentinelBankTaskSpec, "reference_output_mismatch"),
    "wide_hidden": (WideHiddenBankTaskSpec, "model_shape_mismatch"),
    "renamed_params": (RenamedParamsBankTaskSpec, "model_shape_mismatch"),
    "tanh_activation": (TanhActivationBankTaskSpec, "forward_output_mismatch"),
}
"""variant name -> (TaskSpec class, rejection code the gateway must give)."""
