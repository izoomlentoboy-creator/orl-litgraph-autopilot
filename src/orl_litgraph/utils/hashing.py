"""Хеширование текста для дедупликации."""

from __future__ import annotations

import hashlib
import re

_WS_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s]", flags=re.UNICODE)


def normalize_for_hash(text: str) -> str:
    if not text:
        return ""
    s = text.lower()
    s = _PUNCT_RE.sub(" ", s)
    s = _WS_RE.sub(" ", s).strip()
    return s


def title_hash(title: str) -> str:
    return hashlib.sha1(normalize_for_hash(title).encode("utf-8")).hexdigest()


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize_for_hash(text).encode("utf-8")).hexdigest()
