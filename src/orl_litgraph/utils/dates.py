"""Утилиты для работы с датами."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime

_YEAR_RE = re.compile(r"\b(1[89]\d{2}|20\d{2}|21\d{2})\b")


def now_utc_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_iso() -> str:
    return date.today().isoformat()


def parse_year(text: str | None) -> int | None:
    if not text:
        return None
    m = _YEAR_RE.search(str(text))
    if not m:
        return None
    try:
        y = int(m.group(1))
    except ValueError:
        return None
    if 1800 <= y <= 2200:
        return y
    return None


def parse_pubmed_date(parts: dict[str, str | None]) -> str | None:
    """Собирает дату из {'Year': '2023', 'Month': 'Jan', 'Day': '5'}."""
    if not parts:
        return None
    year = parts.get("Year")
    if not year:
        return None
    month = parts.get("Month") or "01"
    day = parts.get("Day") or "01"
    months = {
        "jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05", "jun": "06",
        "jul": "07", "aug": "08", "sep": "09", "oct": "10", "nov": "11", "dec": "12",
    }
    if isinstance(month, str) and not month.isdigit():
        month = months.get(month[:3].lower(), "01")
    try:
        return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
    except (ValueError, TypeError):
        return f"{year}-01-01"
