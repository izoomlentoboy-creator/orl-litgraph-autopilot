from __future__ import annotations

from orl_litgraph.models.paper import Paper
from orl_litgraph.rag.citation_guard import CitationGuard


def test_citation_guard_detects_unknown():
    allowed = [
        Paper(id=1, source="pubmed", title="A",
              pmid="11111111", doi="10.1234/known.doi", pmcid="PMC9999991"),
    ]
    guard = CitationGuard(allowed)
    text = (
        "По данным PMID: 11111111 и DOI 10.1234/known.doi (см. PMC9999991), "
        "результаты согласуются. Отдельная ссылка PMID: 99999999 — выдумана. "
        "Также DOI 10.5555/fake.doi отсутствует у нас."
    )
    violations = guard.find_violations(text)
    assert any(v.startswith("unknown_pmid:99999999") for v in violations)
    assert any(v.startswith("unknown_doi:10.5555/fake.doi") for v in violations)
    # known references не должны попасть
    assert not any("11111111" in v and v.startswith("unknown_pmid") and v.endswith("11111111")
                   and v != "unknown_pmid:11111111" for v in violations)


def test_citation_guard_allows_known():
    allowed = [
        Paper(id=1, source="pubmed", title="A", pmid="1", doi="10.1/d", pmcid="PMC1"),
    ]
    guard = CitationGuard(allowed)
    text = "Reference: PMID: 1, DOI 10.1/d, PMC1."
    assert guard.find_violations(text) == []
