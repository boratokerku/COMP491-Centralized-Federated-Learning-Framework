"""Deliberately non-conforming SMS clients, for the conformance demo and its tests.

Each class is a complete TaskSpec that a site could select with CFL_TASK_SPEC, and each one
makes a single plausible implementation mistake that the conformance check must reject before
training. None of them may be used for real training.

    class                       mistake                               rejection code
    PythonHashSmsTaskSpec       built-in hash() instead of FNV-1a     reference_output_mismatch
    CaseSensitiveSmsTaskSpec    no lower-casing                       reference_output_mismatch
    MaxLen64SmsTaskSpec         max_len 64 instead of 128             invalid_report
    Buckets8192SmsTaskSpec      8192 hash buckets and embedding rows  model_shape_mismatch
    RenamedParamsSmsTaskSpec    emb renamed to embedding              model_shape_mismatch

Try one offline (from backend/):

    CFL_TASK=text CFL_TASK_SPEC=cfl.tasks.text.nonconforming:Buckets8192SmsTaskSpec \\
        python -m cfl.client conformance --manifest ../planning/examples/sms_spam_manifest.json
"""

from __future__ import annotations

import re
import unicodedata

import torch
from torch import nn

from cfl.tasks.text.model import EMBED_DIM, NUM_CLASSES, SmsHashEmbed
from cfl.tasks.text.spec import SmsTaskSpec
from cfl.tasks.text.tokenizer import (
    MAX_LEN,
    NUM_BUCKETS,
    PAD_ID,
    TOKEN_PATTERN,
    encode,
    features,
    fnv1a_32,
)

WRONG_NUM_BUCKETS = 8192
WRONG_MAX_LEN = 64

_TOKEN_RE = re.compile(TOKEN_PATTERN)


def _pad(ids: list[int], max_len: int = MAX_LEN) -> list[int]:
    ids = ids[:max_len]
    return ids + [PAD_ID] * (max_len - len(ids))


class PythonHashSmsTaskSpec(SmsTaskSpec):
    """Hashes features with Python's hash(), which is salted per process (PYTHONHASHSEED), so
    the ids differ from the manifest and even between two runs of the same client."""

    def preprocess(self, raw: dict) -> list[int]:
        return _pad([1 + hash(f) % (NUM_BUCKETS - 1) for f in features(raw["text"])])


class CaseSensitiveSmsTaskSpec(SmsTaskSpec):
    """Skips lower-casing: "FREE" and "free" become different tokens, and upper-case letters
    are dropped by the [a-z0-9]+ pattern."""

    def preprocess(self, raw: dict) -> list[int]:
        tokens = _TOKEN_RE.findall(unicodedata.normalize("NFKC", raw["text"]))
        feats: list[str] = []
        for i, token in enumerate(tokens):
            feats.append(token)
            if i > 0:
                feats.append(f"{tokens[i - 1]}_{token}")
        return _pad([1 + fnv1a_32(f.encode("utf-8")) % (NUM_BUCKETS - 1) for f in feats])


class MaxLen64SmsTaskSpec(SmsTaskSpec):
    """Pads and truncates to 64 ids: the model input has the wrong length."""

    def preprocess(self, raw: dict) -> list[int]:
        return encode(raw["text"], max_len=WRONG_MAX_LEN)


class SmsHashEmbed8192(SmsHashEmbed):
    """sms_hash_embed with a smaller embedding table: emb is [8192, 64], not [16384, 64]."""

    def __init__(self):
        super().__init__()
        self.emb = nn.Embedding(WRONG_NUM_BUCKETS, EMBED_DIM, padding_idx=PAD_ID)


class Buckets8192SmsTaskSpec(SmsTaskSpec):
    """Uses 8192 hash buckets in the tokenizer and, consistently, an 8192-row embedding."""

    def build_model(self) -> torch.nn.Module:
        return SmsHashEmbed8192()

    def preprocess(self, raw: dict) -> list[int]:
        return _pad(
            [
                1 + fnv1a_32(f.encode("utf-8")) % (WRONG_NUM_BUCKETS - 1)
                for f in features(raw["text"])
            ]
        )


class RenamedParamsSmsModel(nn.Module):
    """Same computation as sms_hash_embed, but the embedding is called `embedding`, so the
    state dict cannot be averaged with the other clients' (`emb.weight`)."""

    def __init__(self):
        super().__init__()
        self.embedding = nn.Embedding(NUM_BUCKETS, EMBED_DIM, padding_idx=PAD_ID)
        self.fc1 = nn.Linear(EMBED_DIM, 32)
        self.fc2 = nn.Linear(32, NUM_CLASSES)

    def forward(self, ids: torch.Tensor) -> torch.Tensor:
        mask = (ids != PAD_ID).unsqueeze(-1).to(self.embedding.weight.dtype)
        summed = (self.embedding(ids) * mask).sum(dim=1)
        pooled = summed / mask.sum(dim=1).clamp(min=1.0).sqrt()
        return self.fc2(torch.relu(self.fc1(pooled)))


class RenamedParamsSmsTaskSpec(SmsTaskSpec):
    def build_model(self) -> torch.nn.Module:
        return RenamedParamsSmsModel()


VARIANTS: dict[str, tuple[type[SmsTaskSpec], str]] = {
    "python_hash": (PythonHashSmsTaskSpec, "reference_output_mismatch"),
    "case_sensitive": (CaseSensitiveSmsTaskSpec, "reference_output_mismatch"),
    "max_len_64": (MaxLen64SmsTaskSpec, "invalid_report"),
    "num_buckets_8192": (Buckets8192SmsTaskSpec, "model_shape_mismatch"),
    "renamed_params": (RenamedParamsSmsTaskSpec, "model_shape_mismatch"),
}
"""variant name -> (TaskSpec class, rejection code the gateway must give)."""
