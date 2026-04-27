"""Парсер CSV (формат экспорта eLibrary/PubMed)."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from orl_litgraph.models.paper import Paper
from orl_litgraph.utils.dates import parse_year
from orl_litgraph.utils.hashing import title_hash
from orl_litgraph.utils.ids import normalize_doi, normalize_pmcid, normalize_pmid

TITLE_KEYS = ["title", "название", "tite", "article title"]
ABSTRACT_KEYS = ["abstract", "аннотация", "резюме"]
AUTHORS_KEYS = ["authors", "author", "авторы", "автор"]
JOURNAL_KEYS = ["journal", "source", "журнал", "издание"]
YEAR_KEYS = ["year", "год", "publication year"]
DOI_KEYS = ["doi"]
PMID_KEYS = ["pmid"]
PMCID_KEYS = ["pmcid"]
KEYWORDS_KEYS = ["keywords", "ключевые слова"]
URL_KEYS = ["url", "link", "ссылка"]


def _pick(row: dict[str, str], keys: list[str]) -> str | None:
    for k in keys:
        for actual in row:
            if actual and actual.strip().lower() == k:
                v = row[actual]
                if v is None:
                    continue
                v = str(v).strip()
                if v:
                    return v
    return None


def parse_csv(text: str, source_file: str | None = None) -> list[Paper]:
    if not text:
        return []
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=[",", ";", "\t"])
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    papers: list[Paper] = []
    for row in reader:
        norm_row = {(k or "").strip(): (v or "") for k, v in row.items()}
        title = _pick(norm_row, TITLE_KEYS)
        if not title:
            continue
        abstract = _pick(norm_row, ABSTRACT_KEYS)
        authors_raw = _pick(norm_row, AUTHORS_KEYS) or ""
        authors = [a.strip() for a in authors_raw.replace(";", ",").split(",") if a.strip()]
        journal = _pick(norm_row, JOURNAL_KEYS)
        year = parse_year(_pick(norm_row, YEAR_KEYS))
        doi = normalize_doi(_pick(norm_row, DOI_KEYS))
        pmid = normalize_pmid(_pick(norm_row, PMID_KEYS))
        pmcid = normalize_pmcid(_pick(norm_row, PMCID_KEYS))
        url = _pick(norm_row, URL_KEYS)
        keywords_raw = _pick(norm_row, KEYWORDS_KEYS) or ""
        keywords = [k.strip() for k in keywords_raw.replace(";", ",").split(",") if k.strip()]

        paper = Paper(
            source="elibrary",
            source_file=source_file,
            doi=doi,
            pmid=pmid,
            pmcid=pmcid,
            title=title.strip(),
            abstract=abstract,
            journal=journal,
            year=year,
            authors=authors,
            keywords=keywords,
            url=url,
            title_hash=title_hash(title.strip()),
        )
        papers.append(paper)
    return papers


def parse_csv_file(path: Path) -> list[Paper]:
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    return parse_csv(text, source_file=str(path))
