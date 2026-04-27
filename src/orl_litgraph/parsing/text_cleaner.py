"""Очистка текста после парсинга PDF/HTML/XML."""

from __future__ import annotations

import re
import unicodedata

_HYPHEN_NEWLINE = re.compile(r"-\n(?=\w)")
_MULTI_NEWLINES = re.compile(r"\n{3,}")
_TRAILING_WS = re.compile(r"[ \t]+\n")
_PAGE_NUM = re.compile(r"^\s*\d{1,4}\s*$", flags=re.MULTILINE)


def clean_text(text: str) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = _HYPHEN_NEWLINE.sub("", s)
    s = _PAGE_NUM.sub("", s)
    s = _TRAILING_WS.sub("\n", s)
    s = _MULTI_NEWLINES.sub("\n\n", s)
    return s.strip()
