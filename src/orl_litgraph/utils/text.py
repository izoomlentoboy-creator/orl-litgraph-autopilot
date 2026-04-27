"""Утилиты для работы с текстом."""

from __future__ import annotations

import re

_WS_RE = re.compile(r"\s+")
_SENT_END_RE = re.compile(r"(?<=[\.\?\!])\s+(?=[A-ZА-ЯЁ])")


def collapse_whitespace(text: str) -> str:
    return _WS_RE.sub(" ", text or "").strip()


def safe_lower(text: str | None) -> str:
    return (text or "").lower()


def split_sentences(text: str) -> list[str]:
    if not text:
        return []
    s = collapse_whitespace(text)
    parts = _SENT_END_RE.split(s)
    return [p.strip() for p in parts if p.strip()]


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    # Примерная оценка: 1 токен ~= 4 символа для смешанного латинско-кириллического текста
    return max(1, len(text) // 4)
