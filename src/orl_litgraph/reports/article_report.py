"""Сохранение черновика статьи в файл."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path


def slugify(value: str) -> str:
    value = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE).strip().lower()
    value = re.sub(r"[\s-]+", "-", value)
    return value[:80] or "topic"


def save_article_draft(
    out_dir: Path,
    template_key: str,
    topic: str,
    text: str,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    fname = f"{template_key}_{slugify(topic)}_{date_str}.md"
    path = out_dir / fname
    path.write_text(text, encoding="utf-8")
    return path
