"""Нормализация идентификаторов: PMID, PMCID, DOI."""

from __future__ import annotations

import re

_PMID_RE = re.compile(r"^\d{1,9}$")
_PMCID_RE = re.compile(r"^PMC\d+$", re.IGNORECASE)
_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$", re.IGNORECASE)


def normalize_pmid(value: str | None) -> str | None:
    if not value:
        return None
    s = str(value).strip()
    if not s:
        return None
    if _PMID_RE.match(s):
        return s
    return None


def normalize_pmcid(value: str | None) -> str | None:
    if not value:
        return None
    s = str(value).strip().upper()
    if not s:
        return None
    if not s.startswith("PMC"):
        s = "PMC" + s
    return s if _PMCID_RE.match(s) else None


def normalize_doi(value: str | None) -> str | None:
    if not value:
        return None
    s = str(value).strip().lower()
    if s.startswith("https://doi.org/"):
        s = s[len("https://doi.org/"):]
    elif s.startswith("http://doi.org/"):
        s = s[len("http://doi.org/"):]
    elif s.startswith("doi:"):
        s = s[4:].strip()
    return s if _DOI_RE.match(s) else None
