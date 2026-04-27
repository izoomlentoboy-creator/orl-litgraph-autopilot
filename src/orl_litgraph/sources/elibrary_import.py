"""Импорт локальных файлов eLibrary. Никакого скрейпа сайта."""

from __future__ import annotations

import logging
from pathlib import Path

from orl_litgraph.models.paper import Paper
from orl_litgraph.parsing.bibtex_parser import parse_bibtex_file
from orl_litgraph.parsing.csv_parser import parse_csv_file
from orl_litgraph.parsing.pdf_parser import extract_text_from_pdf
from orl_litgraph.parsing.ris_parser import parse_ris_file
from orl_litgraph.parsing.text_cleaner import clean_text
from orl_litgraph.parsing.xml_parser import parse_pubmed_xml_file
from orl_litgraph.utils.hashing import title_hash

log = logging.getLogger(__name__)


def _paper_from_pdf(pdf_path: Path) -> Paper | None:
    text = extract_text_from_pdf(pdf_path)
    if not text:
        return None
    title = pdf_path.stem.replace("_", " ").strip()
    paper = Paper(
        source="elibrary",
        source_file=str(pdf_path),
        title=title,
        abstract=text[:1000],
        local_path=str(pdf_path),
        full_text_available=True,
        full_text_extracted=True,
        title_hash=title_hash(title),
    )
    paper.__pydantic_extra__ = {"full_text": text}  # type: ignore[attr-defined]
    return paper


def _paper_from_txt(txt_path: Path) -> Paper | None:
    try:
        text = txt_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    text = clean_text(text)
    if not text:
        return None
    title = txt_path.stem.replace("_", " ").strip()
    paper = Paper(
        source="elibrary",
        source_file=str(txt_path),
        title=title,
        abstract=text[:1000],
        local_path=str(txt_path),
        full_text_available=True,
        full_text_extracted=True,
        title_hash=title_hash(title),
    )
    paper.__pydantic_extra__ = {"full_text": text}  # type: ignore[attr-defined]
    return paper


def import_elibrary_inbox(inbox_dir: Path | str) -> list[tuple[Paper, str | None]]:
    """Сканирует папку и возвращает список (paper, full_text)."""
    inbox = Path(inbox_dir)
    if not inbox.exists():
        log.info("Папка eLibrary inbox %s не существует", inbox)
        return []

    out: list[tuple[Paper, str | None]] = []
    for f in sorted(inbox.rglob("*")):
        if not f.is_file():
            continue
        if f.name.startswith(".") or f.name == ".gitkeep":
            continue
        suffix = f.suffix.lower()
        try:
            if suffix == ".ris":
                for paper in parse_ris_file(f):
                    out.append((paper, None))
            elif suffix in {".bib", ".bibtex"}:
                for paper in parse_bibtex_file(f):
                    out.append((paper, None))
            elif suffix == ".csv":
                for paper in parse_csv_file(f):
                    out.append((paper, None))
            elif suffix == ".xml":
                for paper in parse_pubmed_xml_file(f):
                    paper.source = "elibrary"
                    paper.source_file = str(f)
                    out.append((paper, None))
            elif suffix == ".pdf":
                paper = _paper_from_pdf(f)
                if paper:
                    text = (paper.__pydantic_extra__ or {}).get("full_text")  # type: ignore[attr-defined]
                    out.append((paper, text))
            elif suffix == ".txt":
                paper = _paper_from_txt(f)
                if paper:
                    text = (paper.__pydantic_extra__ or {}).get("full_text")  # type: ignore[attr-defined]
                    out.append((paper, text))
            else:
                log.debug("Пропуск файла с неподдерживаемым расширением: %s", f)
        except Exception as exc:  # noqa: BLE001
            log.warning("Ошибка парсинга %s: %s", f, exc)
    return out
