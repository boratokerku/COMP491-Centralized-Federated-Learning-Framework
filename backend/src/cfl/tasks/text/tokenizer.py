"""Hashing tokenizer for the text task. Runs on the client side.

Federated text models need every client to map a token to the same embedding row, but no
vocabulary can be built centrally because the server never sees client data. Tokens are
therefore hashed into a fixed number of buckets. The procedure below is the contract that
independent implementations must reproduce exactly (it is simple enough for any language):

1. Unicode NFKC normalization.
2. Emit structural spam-signal meta-tokens from the normalized text (currency, URL, phone
   number, shortcode, uppercase word/ratio, digit counts, punctuation, length buckets) so
   surface cues are preserved before lower-casing and never truncated.
3. Lower-case and extract [a-z0-9]+ tokens; normalize pure-digit tokens of length >= 5 to
   `__num_long__` and shorter pure-digit tokens to `__num__` so unseen phone numbers and
   amounts generalize across clients.
4. Interleave unigrams and bigrams: t0, t1, t0_t1, t2, t1_t2, ...
5. id = 1 + FNV-1a-32(utf8(feature)) mod (NUM_BUCKETS - 1); id 0 is padding.
6. Keep the first MAX_LEN ids and right-pad with 0.

Never use Python's built-in hash(): it is randomized per process.
"""

from __future__ import annotations

import re
import unicodedata

import numpy as np

TOKENIZER_VERSION = "2.0.0"
NUM_BUCKETS = 16384
MAX_LEN = 128
PAD_ID = 0

TOKEN_PATTERN = r"[a-z0-9]+"

_TOKEN_RE = re.compile(TOKEN_PATTERN)
_URL_RE = re.compile(r"(https?://|www\.|\.co\.uk|\.com|\.net|\.org|wap\.)", re.IGNORECASE)
_CURRENCY_RE = re.compile(r"[£$€]|\b\d+\s?(?:p|gbp|usd|eur|pounds?|cash)\b", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?:\+?\d[\d\-\s]{6,}\d)")
_SHORTCODE_RE = re.compile(r"\b\d{4,6}\b")
_UPPER_WORD_RE = re.compile(r"\b[A-Z]{3,}\b")

_FNV_OFFSET = 0x811C9DC5
_FNV_PRIME = 0x01000193


def fnv1a_32(data: bytes) -> int:
    h = _FNV_OFFSET
    for byte in data:
        h ^= byte
        h = (h * _FNV_PRIME) & 0xFFFFFFFF
    return h


def _meta_features(raw: str) -> list[str]:
    out: list[str] = []
    n_chars = len(raw)
    n_digits = sum(c.isdigit() for c in raw)
    n_alpha = sum(c.isalpha() for c in raw)
    n_upper = sum(c.isupper() for c in raw)
    if _CURRENCY_RE.search(raw):
        out.append("__meta_currency__")
    if _URL_RE.search(raw):
        out.append("__meta_url__")
    if _PHONE_RE.search(raw):
        out.append("__meta_phone__")
    if _SHORTCODE_RE.search(raw):
        out.append("__meta_shortcode__")
    if _UPPER_WORD_RE.search(raw):
        out.append("__meta_upper_word__")
    if n_alpha >= 6 and (n_upper / n_alpha) > 0.25:
        out.append("__meta_upper_high__")
    if n_digits >= 3:
        out.append("__meta_digits_3p__")
    if n_digits >= 8:
        out.append("__meta_digits_8p__")
    if "!" in raw:
        out.append("__meta_excl__")
    if "/" in raw or ":" in raw:
        out.append("__meta_slash_colon__")
    if n_chars >= 80:
        out.append("__meta_len_80p__")
    if n_chars >= 120:
        out.append("__meta_len_120p__")
    return out


def _normalize_token(token: str) -> str:
    if token.isdigit():
        return "__num_long__" if len(token) >= 5 else "__num__"
    return token


def features(text: str) -> list[str]:
    raw = unicodedata.normalize("NFKC", text)
    out = _meta_features(raw)
    tokens = [_normalize_token(t) for t in _TOKEN_RE.findall(raw.lower())]
    for i, token in enumerate(tokens):
        out.append(token)
        if i > 0:
            out.append(f"{tokens[i - 1]}_{token}")
    return out


def feature_id(feature: str) -> int:
    return 1 + fnv1a_32(feature.encode("utf-8")) % (NUM_BUCKETS - 1)


def encode(text: str, max_len: int = MAX_LEN) -> list[int]:
    ids = [feature_id(f) for f in features(text)[:max_len]]
    return ids + [PAD_ID] * (max_len - len(ids))


def encode_batch(texts: list[str], max_len: int = MAX_LEN) -> np.ndarray:
    """int64 array of shape [len(texts), max_len]: the model input."""
    return np.array([encode(t, max_len) for t in texts], dtype=np.int64).reshape(-1, max_len)
