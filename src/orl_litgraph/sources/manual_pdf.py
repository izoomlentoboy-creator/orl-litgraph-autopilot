"""Импорт PDF, которые пользователь сам положил в папку manual_pdf."""

from __future__ import annotations

import logging
from pathlib import Path

from orl_litgraph.models.paper import Paper
from orl_litgraph.parsing.pdf_parser import extract_text_from_pdf
from orl_litgraph.utils.hashing import title_hash

log = logging.getLogger(__name__)


def import_manual_pdf_inbox(inbox_dir: Path | str) -> list[tuple[Paper, str]]:
    inbox = Path(inbox_dir)
    if not inbox.exists():
        log.info("Папка manual_pdf inbox %s не существует", inbox)
        return []

    out: list[tuple[Paper, str]] = []
    for f in sorted(inbox.rglob("*.pdf")):
        if not f.is_file() or f.name.startswith("."):
            continue
        try:
            text = extract_text_from_pdf(f)
            if not text:
                log.warning("PDF %s не дал текста (возможно, скан без OCR)", f)
                continue
            title = f.stem.replace("_", " ").strip()
            paper = Paper(
                source="manual_pdf",
                source_file=str(f),
                title=title,
                abstract=text[:1000],
                local_path=str(f),
                full_text_available=True,
                full_text_extracted=True,
                title_hash=title_hash(title),
            )
            out.append((paper, text))
        except Exception as exc:  # noqa: BLE001
            log.warning("Ошибка чтения PDF %s: %s", f, exc)
    return out
