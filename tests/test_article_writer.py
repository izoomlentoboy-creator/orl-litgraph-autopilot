from __future__ import annotations

from orl_litgraph.drafting.article_planner import plan_article
from orl_litgraph.drafting.article_writer import ArticleWriter
from orl_litgraph.models.extraction import Extraction
from orl_litgraph.models.paper import Paper
from orl_litgraph.rag.retriever import RetrievalResult


def _make_papers() -> list[Paper]:
    return [
        Paper(id=1, source="pubmed", title="CRS deep learning study",
              abstract="CNN for CRS imaging.", year=2024,
              pmid="11111111", doi="10.1234/known.crs.2024",
              authors=["Ivanov A", "Smith J"]),
        Paper(id=2, source="pubmed", title="Hearing loss ML screening",
              abstract="Random forest on audiograms.", year=2023,
              pmid="22222222", doi="10.1234/known.hearing.2023",
              authors=["Petrov B"]),
        Paper(id=3, source="elibrary", title="Russian CRS biologics",
              abstract="Российский опыт биологической терапии.",
              year=2022, doi="10.5678/known.elibrary.2022",
              authors=["Иванов А."]),
    ]


def _make_hits(papers: list[Paper]) -> list[RetrievalResult]:
    return [
        RetrievalResult(chunk_id=10 + i, paper_id=p.id, text=p.abstract or "",
                        section="abstract", score=1.0 - 0.1 * i)
        for i, p in enumerate(papers)
    ]


def test_article_writer_no_unsupported_citations():
    papers = _make_papers()
    hits = _make_hits(papers)
    plan = plan_article(
        topic="хронический риносинусит",
        template_key="narrative_review",
        template_meta={"name": "Narrative review"},
        hits=hits,
        papers_by_id={p.id: p for p in papers},
    )
    extractions = {
        1: Extraction(paper_id=1, ent_subfield="rhinology", study_type="cohort",
                      ai_method="CNN", evidence_level="moderate"),
        2: Extraction(paper_id=2, ent_subfield="audiology", study_type="diagnostic_accuracy",
                      ai_method="Random Forest", evidence_level="low"),
    }
    drafted = ArticleWriter().write(plan, papers, extractions)
    assert drafted.text
    assert "Черновик" in drafted.text
    # Citation check: никаких неизвестных ссылок не должно быть
    assert drafted.citation_check["ok"], drafted.citation_check
    # Ledger содержит хотя бы одно утверждение, поддержанное источниками
    summary = drafted.claim_ledger.summary()
    assert summary["total"] >= 1
    # В тексте есть пометка о Claim Ledger
    assert "Claim Ledger" in drafted.text
    # Нет сценария «выдумали PMID» — все упомянутые id из allowed
    assert "PMID" in drafted.text or "DOI" in drafted.text


def test_article_writer_handles_no_sources():
    plan = plan_article(
        topic="редкая тема",
        template_key="narrative_review",
        template_meta={"name": "Narrative review"},
        hits=[],
        papers_by_id={},
    )
    drafted = ArticleWriter().write(plan, [], {})
    assert "Данных недостаточно" in drafted.text
    assert drafted.citation_check["ok"]
