"""Простой парсер BibTeX без внешних зависимостей."""

from __future__ import annotations

import re
from pathlib import Path

from orl_litgraph.models.paper import Paper
from orl_litgraph.utils.dates import parse_year
from orl_litgraph.utils.hashing import title_hash
from orl_litgraph.utils.ids import normalize_doi, normalize_pmid

_ENTRY_RE = re.compile(r"@(\w+)\s*\{\s*([^,]+),", flags=re.MULTILINE)


def _extract_entry_fields(entry_body: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    pos = 0
    n = len(entry_body)
    while pos < n:
        m = re.match(r"\s*([a-zA-Z][a-zA-Z0-9_-]*)\s*=\s*", entry_body[pos:])
        if not m:
            break
        key = m.group(1).lower()
        pos += m.end()
        if pos >= n:
            break
        ch = entry_body[pos]
        if ch == "{":
            depth = 0
            start = pos
            while pos < n:
                c = entry_body[pos]
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                    if depth == 0:
                        break
                pos += 1
            value = entry_body[start + 1:pos]
            pos += 1
        elif ch == '"':
            start = pos
            pos += 1
            while pos < n and entry_body[pos] != '"':
                pos += 1
            value = entry_body[start + 1:pos]
            pos += 1
        else:
            start = pos
            while pos < n and entry_body[pos] not in ",}":
                pos += 1
            value = entry_body[start:pos].strip()
        fields[key] = re.sub(r"\s+", " ", value).strip().strip(",").strip()
        # Пропускаем разделитель
        while pos < n and entry_body[pos] in ", \n\t\r":
            pos += 1
    return fields


def _split_entries(text: str) -> list[tuple[str, str]]:
    """Разделяет текст на (тип_записи, тело_внутри_фигурных_скобок)."""
    entries: list[tuple[str, str]] = []
    i = 0
    n = len(text)
    while i < n:
        m = re.search(r"@(\w+)\s*\{", text[i:])
        if not m:
            break
        entry_type = m.group(1).lower()
        start = i + m.end()
        depth = 1
        j = start
        while j < n and depth > 0:
            c = text[j]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            j += 1
        body = text[start:j - 1] if depth == 0 else text[start:j]
        # Убираем citekey
        body = body.split(",", 1)[1] if "," in body else body
        entries.append((entry_type, body))
        i = j
    return entries


def parse_bibtex(text: str, source_file: str | None = None) -> list[Paper]:
    papers: list[Paper] = []
    for entry_type, body in _split_entries(text):
        if entry_type in {"comment", "preamble", "string"}:
            continue
        fields = _extract_entry_fields(body)
        title = fields.get("title")
        if not title:
            continue
        title = title.strip()
        abstract = fields.get("abstract")
        authors_raw = fields.get("author") or ""
        authors = [a.strip() for a in re.split(r"\s+and\s+", authors_raw, flags=re.IGNORECASE) if a.strip()]
        journal = fields.get("journal") or fields.get("booktitle")
        year = parse_year(fields.get("year") or fields.get("date"))
        doi = normalize_doi(fields.get("doi"))
        pmid = normalize_pmid(fields.get("pmid"))
        url = fields.get("url")
        keywords_raw = fields.get("keywords") or ""
        keywords = [k.strip() for k in re.split(r"[;,]", keywords_raw) if k.strip()]
        paper = Paper(
            source="elibrary",
            source_file=source_file,
            doi=doi,
            pmid=pmid,
            title=title,
            abstract=abstract,
            journal=journal,
            year=year,
            authors=authors,
            keywords=keywords,
            url=url,
            title_hash=title_hash(title),
        )
        papers.append(paper)
    return papers


def parse_bibtex_file(path: Path) -> list[Paper]:
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    return parse_bibtex(text, source_file=str(path))
