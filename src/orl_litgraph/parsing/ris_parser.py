"""Парсер RIS (Research Information Systems)."""

from __future__ import annotations

import re
from pathlib import Path

from orl_litgraph.models.paper import Paper
from orl_litgraph.utils.dates import parse_year
from orl_litgraph.utils.hashing import title_hash
from orl_litgraph.utils.ids import normalize_doi, normalize_pmid

_TAG_RE = re.compile(r"^([A-Z][A-Z0-9])\s+-\s*(.*)$")


def _parse_records(text: str) -> list[dict[str, list[str]]]:
    records: list[dict[str, list[str]]] = []
    current: dict[str, list[str]] = {}
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not line:
            continue
        m = _TAG_RE.match(line)
        if not m:
            # Продолжение предыдущего поля
            if current:
                last_key = next(reversed(current))
                if current[last_key]:
                    current[last_key][-1] = current[last_key][-1] + " " + line.strip()
            continue
        tag, value = m.group(1), m.group(2).strip()
        if tag == "ER":
            if current:
                records.append(current)
            current = {}
            continue
        current.setdefault(tag, []).append(value)
    if current:
        records.append(current)
    return records


def parse_ris(text: str, source_file: str | None = None) -> list[Paper]:
    papers: list[Paper] = []
    for rec in _parse_records(text):
        title = (rec.get("TI") or rec.get("T1") or rec.get("BT") or [""])[0]
        if not title:
            continue
        abstract_parts = rec.get("AB") or rec.get("N2") or []
        abstract = "\n".join(abstract_parts).strip() or None
        authors = rec.get("AU") or rec.get("A1") or rec.get("A2") or []
        journal = (rec.get("JO") or rec.get("JF") or rec.get("J2") or rec.get("T2") or [""])[0] or None
        py = (rec.get("PY") or rec.get("Y1") or [""])[0]
        year = parse_year(py)
        pubdate = (rec.get("DA") or rec.get("Y1") or rec.get("PY") or [""])[0] or None

        doi = None
        for key in ("DO", "DI"):
            for v in rec.get(key, []):
                doi = normalize_doi(v) or doi
        pmid = None
        for v in rec.get("AN", []) + rec.get("ID", []):
            pmid = normalize_pmid(v) or pmid
        pmcid = None
        url = (rec.get("UR") or rec.get("L1") or [None])[0]
        keywords = []
        for v in rec.get("KW", []):
            keywords.extend([w.strip() for w in re.split(r"[;,]", v) if w.strip()])
        language = (rec.get("LA") or [None])[0]

        paper = Paper(
            source="elibrary",
            source_file=source_file,
            pmid=pmid,
            pmcid=pmcid,
            doi=doi,
            title=title.strip(),
            abstract=abstract,
            language=language,
            journal=journal,
            publication_date=pubdate,
            year=year,
            authors=[a.strip() for a in authors if a.strip()],
            keywords=keywords,
            url=url,
            title_hash=title_hash(title.strip()),
        )
        papers.append(paper)
    return papers


def parse_ris_file(path: Path) -> list[Paper]:
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    return parse_ris(text, source_file=str(path))
