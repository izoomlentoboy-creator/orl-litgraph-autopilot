"""Эвристическое извлечение PICO."""

from __future__ import annotations

import re

POPULATION_RE = re.compile(
    r"(?:patients?|participants?|children|adults?|пациент(?:ов|ы|ам)?|больн(?:ых|ые))"
    r"[^\.\n]{0,160}",
    flags=re.IGNORECASE,
)
INTERVENTION_RE = re.compile(
    r"(?:treated with|underwent|использовани[ея]|применени[ея]|intervention|with the use of)"
    r"[^\.\n]{0,160}",
    flags=re.IGNORECASE,
)
COMPARATOR_RE = re.compile(
    r"(?:compared (?:to|with)|versus|сравнени[ия] с|vs\.?)\s+[^\.\n]{0,120}",
    flags=re.IGNORECASE,
)
OUTCOMES_RE = re.compile(
    r"(?:outcomes?|primary outcome|secondary outcome|sensitivity|specificity|auc|"
    r"исход[ыа]|чувствительност|специфичност|точност)\s*[:,]?[^\.\n]{0,160}",
    flags=re.IGNORECASE,
)
DATASET_SIZE_RE = re.compile(
    r"\b(\d{2,7})\s*(?:patients?|samples?|images?|participants?|случа|пациент|изображен)",
    flags=re.IGNORECASE,
)
LIMITATIONS_RE = re.compile(
    r"(?:limitations?|ограничен)[^\.\n]{0,200}",
    flags=re.IGNORECASE,
)


def _first_match(regex: re.Pattern[str], text: str) -> str | None:
    if not text:
        return None
    m = regex.search(text)
    if not m:
        return None
    return m.group(0).strip().rstrip(".")


def extract_pico(title: str | None, abstract: str | None) -> dict[str, str | None]:
    text = " ".join([title or "", abstract or ""]).strip()
    if not text:
        return {
            "population": None,
            "intervention": None,
            "comparator": None,
            "outcomes": None,
            "dataset_size": None,
            "limitations": None,
        }
    population = _first_match(POPULATION_RE, text)
    intervention = _first_match(INTERVENTION_RE, text)
    comparator = _first_match(COMPARATOR_RE, text)
    outcomes = _first_match(OUTCOMES_RE, text)
    limitations = _first_match(LIMITATIONS_RE, text)
    ds = DATASET_SIZE_RE.search(text)
    dataset_size = ds.group(0) if ds else None

    def _trim(s: str | None, n: int = 220) -> str | None:
        if not s:
            return None
        return s[:n]

    return {
        "population": _trim(population),
        "intervention": _trim(intervention),
        "comparator": _trim(comparator),
        "outcomes": _trim(outcomes),
        "dataset_size": _trim(dataset_size),
        "limitations": _trim(limitations),
    }
