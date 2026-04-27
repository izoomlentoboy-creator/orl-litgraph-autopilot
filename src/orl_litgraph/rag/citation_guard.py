"""CitationGuard: запрещает «ссылки», которых нет в локальной базе."""

from __future__ import annotations

import re

from orl_litgraph.models.paper import Paper

DOI_RE = re.compile(r"10\.\d{4,9}/\S+", flags=re.IGNORECASE)
PMID_RE = re.compile(r"\bPMID[:\s]*?(\d{1,9})\b", flags=re.IGNORECASE)
PMCID_RE = re.compile(r"\bPMC\d+\b", flags=re.IGNORECASE)

_DOI_TRAILING = ".,;:)]}>\"'"


def _normalize_doi(value: str) -> str:
    return value.lower().rstrip(_DOI_TRAILING)


class CitationGuard:
    def __init__(self, allowed_papers: list[Paper]) -> None:
        self.allowed_dois = {_normalize_doi(p.doi) for p in allowed_papers if p.doi}
        self.allowed_pmids = {p.pmid for p in allowed_papers if p.pmid}
        self.allowed_pmcids = {(p.pmcid or "").upper() for p in allowed_papers if p.pmcid}
        self.allowed_paper_ids = {p.id for p in allowed_papers if p.id}

    def find_violations(self, text: str) -> list[str]:
        violations: list[str] = []
        for m in DOI_RE.finditer(text or ""):
            doi = _normalize_doi(m.group(0))
            if doi not in self.allowed_dois:
                violations.append(f"unknown_doi:{doi}")
        for m in PMID_RE.finditer(text or ""):
            if m.group(1) not in self.allowed_pmids:
                violations.append(f"unknown_pmid:{m.group(1)}")
        for m in PMCID_RE.finditer(text or ""):
            if m.group(0).upper() not in self.allowed_pmcids:
                violations.append(f"unknown_pmcid:{m.group(0)}")
        return violations

    def is_paper_allowed(self, paper_id: int) -> bool:
        return paper_id in self.allowed_paper_ids
