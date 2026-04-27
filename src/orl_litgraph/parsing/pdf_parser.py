"""Извлечение текста из PDF. Использует pypdf, опционально pymupdf."""

from __future__ import annotations

import logging
from pathlib import Path

from orl_litgraph.parsing.text_cleaner import clean_text

log = logging.getLogger(__name__)


def extract_text_from_pdf(path: Path | str) -> str:
    p = Path(path)
    if not p.exists():
        return ""
    # Сначала пробуем pymupdf, если установлен — он быстрее и точнее
    try:
        import fitz  # type: ignore[import-not-found]

        text_parts: list[str] = []
        with fitz.open(str(p)) as doc:
            for page in doc:
                text_parts.append(page.get_text("text"))
        return clean_text("\n".join(text_parts))
    except ImportError:
        pass
    except Exception as exc:  # pragma: no cover - depends on install
        log.warning("pymupdf не смог прочитать %s: %s", p, exc)

    try:
        from pypdf import PdfReader

        reader = PdfReader(str(p))
        parts: list[str] = []
        for page in reader.pages:
            try:
                parts.append(page.extract_text() or "")
            except Exception as exc:  # pragma: no cover
                log.warning("pypdf: ошибка на странице %s: %s", p, exc)
        return clean_text("\n".join(parts))
    except Exception as exc:
        log.warning("Не удалось извлечь текст из PDF %s: %s", p, exc)
        return ""
