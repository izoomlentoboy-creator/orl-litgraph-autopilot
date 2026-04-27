"""Эвристический сплит на секции IMRaD."""

from __future__ import annotations

import re

SECTION_HEADERS = [
    ("abstract", r"^\s*(abstract|аннотация|резюме)\b"),
    ("introduction", r"^\s*(introduction|background|введение|обзор\s+литературы)\b"),
    ("methods", r"^\s*(methods?|methodology|materials\s+and\s+methods|материалы\s+и\s+методы|методы)\b"),
    ("results", r"^\s*(results?|findings|результаты)\b"),
    ("discussion", r"^\s*(discussion|обсуждение)\b"),
    ("conclusion", r"^\s*(conclusion[s]?|заключение|выводы)\b"),
    ("references", r"^\s*(references|литература|список\s+литературы|библиография)\b"),
]

_COMPILED = [(name, re.compile(pat, flags=re.IGNORECASE | re.MULTILINE)) for name, pat in SECTION_HEADERS]


def split_sections(text: str) -> list[tuple[str, str]]:
    """Возвращает список (section_name, body)."""
    if not text:
        return []
    matches: list[tuple[int, str]] = []
    for name, regex in _COMPILED:
        for m in regex.finditer(text):
            matches.append((m.start(), name))
    matches.sort()

    if not matches:
        return [("body", text.strip())]

    out: list[tuple[str, str]] = []
    if matches[0][0] > 0:
        head = text[: matches[0][0]].strip()
        if head:
            out.append(("preamble", head))

    for i, (pos, name) in enumerate(matches):
        end = matches[i + 1][0] if i + 1 < len(matches) else len(text)
        body = text[pos:end].strip()
        # Убираем сам заголовок из тела
        body_lines = body.split("\n", 1)
        if len(body_lines) > 1:
            body = body_lines[1].strip()
        else:
            body = ""
        if body:
            out.append((name, body))
    return out
