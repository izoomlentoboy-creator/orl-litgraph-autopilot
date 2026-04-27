"""Главный orchestrator — `run --once`."""

from __future__ import annotations

import logging
import os
from typing import Any

from orl_litgraph.config import Settings, load_queries
from orl_litgraph.graph.graph_export import (
    export_graphml,
    export_json,
    export_markdown_summary,
)
from orl_litgraph.graph.knowledge_graph import build_knowledge_graph
from orl_litgraph.models.entities import Topic
from orl_litgraph.models.extraction import Extraction
from orl_litgraph.models.paper import Paper
from orl_litgraph.nlp.chunking import chunk_paper
from orl_litgraph.nlp.claim_extractor import extract_claim_candidates
from orl_litgraph.nlp.classifiers import (
    classify_ai_method,
    classify_ent_subfield,
    classify_study_type,
)
from orl_litgraph.nlp.evidence_level import estimate_evidence_level
from orl_litgraph.nlp.pico_extractor import extract_pico
from orl_litgraph.nlp.topic_modeling import fit_topics
from orl_litgraph.rag.retriever import Retriever
from orl_litgraph.reports.daily_report import generate_daily_report
from orl_litgraph.reports.trend_report import generate_trend_report
from orl_litgraph.sources.elibrary_import import import_elibrary_inbox
from orl_litgraph.sources.manual_pdf import import_manual_pdf_inbox
from orl_litgraph.sources.pmc_oa import PMCClient
from orl_litgraph.sources.pubmed import PubMedClient
from orl_litgraph.storage.database import Database
from orl_litgraph.storage.migrations import ensure_schema
from orl_litgraph.storage.repositories import (
    ChunkRepository,
    ClaimRepository,
    ExtractionRepository,
    JobRepository,
    KnowledgeEdgeRepository,
    PaperRepository,
    ReportRepository,
    SourceEventRepository,
    TopicRepository,
)
from orl_litgraph.utils.hashing import content_hash, title_hash

log = logging.getLogger("orl_litgraph.automation.jobs")


def _persist_paper(paper_repo: PaperRepository, chunk_repo: ChunkRepository,
                   paper: Paper, full_text: str | None) -> int:
    if not paper.title_hash:
        paper.title_hash = title_hash(paper.title)
    if full_text and not paper.content_hash:
        paper.content_hash = content_hash(full_text)
    elif paper.abstract and not paper.content_hash:
        paper.content_hash = content_hash(paper.abstract)
    paper_id = paper_repo.upsert(paper)
    paper.id = paper_id

    chunks = chunk_paper(paper, full_text=full_text)
    if chunks:
        chunk_repo.replace_for_paper(paper_id, chunks)
    return paper_id


def _process_extractions(papers: list[Paper], extraction_repo: ExtractionRepository) -> dict[int, Extraction]:
    out: dict[int, Extraction] = {}
    for paper in papers:
        if not paper.id:
            continue
        study_type = classify_study_type(paper.title, paper.abstract)
        ext = Extraction(
            paper_id=paper.id,
            ent_subfield=classify_ent_subfield(paper.title, paper.abstract, paper.mesh_terms),
            study_type=study_type,
            ai_method=classify_ai_method(paper.title, paper.abstract),
            evidence_level=estimate_evidence_level(paper.title, paper.abstract, study_type),
            extraction_confidence=0.5,
        )
        pico = extract_pico(paper.title, paper.abstract)
        ext.population = pico["population"]
        ext.intervention = pico["intervention"]
        ext.comparator = pico["comparator"]
        ext.outcomes = pico["outcomes"]
        ext.dataset_size = pico["dataset_size"]
        ext.limitations = pico["limitations"]
        extraction_repo.upsert(ext)
        out[paper.id] = ext
    return out


def _ingest_pubmed(settings: Settings, paper_repo: PaperRepository,
                   chunk_repo: ChunkRepository, source_events: SourceEventRepository,
                   stats: dict[str, Any]) -> list[Paper]:
    queries = load_queries()
    if not queries:
        return []
    new_papers: list[Paper] = []
    try:
        with PubMedClient(settings) as client:
            for q in queries:
                try:
                    papers = client.search_and_fetch(
                        q["query"],
                        retmax=settings.pubmed.retmax_per_query,
                        days_back=settings.pubmed.days_back,
                    )
                    source_events.log("pubmed", "query_ok", {"query": q["query"], "count": len(papers)})
                    for paper in papers:
                        paper.source = "pubmed"
                        existing_id = paper_repo.find_existing_id(paper)
                        pid = _persist_paper(paper_repo, chunk_repo, paper, full_text=None)
                        if not existing_id:
                            new_papers.append(paper_repo.get(pid))
                except Exception as exc:  # noqa: BLE001
                    log.warning("PubMed запрос %s: %s", q["query"], exc)
                    source_events.log("pubmed", "error", {"query": q["query"], "error": str(exc)})
    except Exception as exc:  # noqa: BLE001
        log.warning("PubMed недоступен: %s", exc)
        source_events.log("pubmed", "error", {"error": str(exc)})
    stats["pubmed_new"] = len(new_papers)
    return new_papers


def _ingest_pmc(settings: Settings, paper_repo: PaperRepository,
                chunk_repo: ChunkRepository, source_events: SourceEventRepository,
                stats: dict[str, Any]) -> int:
    if not settings.pmc.download_full_text:
        return 0
    candidates = [p for p in paper_repo.all() if p.pmcid and not p.full_text_extracted]
    if not candidates:
        return 0
    candidates = candidates[: settings.pmc.max_full_texts_per_run]
    fetched = 0
    try:
        with PMCClient(settings) as client:
            for paper in candidates:
                try:
                    full_text, license_text = client.fetch_full_text(paper.pmcid)
                    if not full_text:
                        continue
                    if settings.pmc.only_open_access and not client.is_license_safe(license_text):
                        source_events.log(
                            "pmc",
                            "skipped_non_oa",
                            {"pmcid": paper.pmcid, "license": license_text},
                        )
                        continue
                    paper.license = license_text
                    paper.full_text_available = True
                    paper.full_text_extracted = True
                    paper.content_hash = content_hash(full_text)
                    paper.source = paper.source or "pubmed"
                    _persist_paper(paper_repo, chunk_repo, paper, full_text=full_text)
                    fetched += 1
                except Exception as exc:  # noqa: BLE001
                    source_events.log("pmc", "error",
                                      {"pmcid": paper.pmcid, "error": str(exc)})
    except Exception as exc:  # noqa: BLE001
        log.warning("PMC недоступен: %s", exc)
        source_events.log("pmc", "error", {"error": str(exc)})
    stats["pmc_full_texts"] = fetched
    return fetched


def _ingest_elibrary(settings: Settings, paper_repo: PaperRepository,
                     chunk_repo: ChunkRepository, source_events: SourceEventRepository,
                     stats: dict[str, Any]) -> int:
    inbox = settings.elibrary_inbox()
    items = import_elibrary_inbox(inbox)
    new = 0
    for paper, full_text in items:
        try:
            existing = paper_repo.find_existing_id(paper)
            _persist_paper(paper_repo, chunk_repo, paper, full_text=full_text)
            if not existing:
                new += 1
            # Удаляем raw PDF при необходимости
            if (settings.storage.delete_raw_pdfs_after_extraction
                    and paper.local_path
                    and paper.local_path.lower().endswith(".pdf")
                    and full_text):
                try:
                    os.remove(paper.local_path)
                except OSError:
                    pass
        except Exception as exc:  # noqa: BLE001
            source_events.log("elibrary", "error",
                              {"file": paper.source_file, "error": str(exc)})
    stats["elibrary_new"] = new
    return new


def _ingest_manual_pdf(settings: Settings, paper_repo: PaperRepository,
                       chunk_repo: ChunkRepository, source_events: SourceEventRepository,
                       stats: dict[str, Any]) -> int:
    inbox = settings.manual_pdf_inbox()
    items = import_manual_pdf_inbox(inbox)
    new = 0
    for paper, full_text in items:
        try:
            existing = paper_repo.find_existing_id(paper)
            _persist_paper(paper_repo, chunk_repo, paper, full_text=full_text)
            if not existing:
                new += 1
            if (settings.storage.delete_raw_pdfs_after_extraction
                    and paper.local_path and full_text):
                try:
                    os.remove(paper.local_path)
                except OSError:
                    pass
        except Exception as exc:  # noqa: BLE001
            source_events.log("manual_pdf", "error",
                              {"file": paper.source_file, "error": str(exc)})
    stats["manual_pdf_new"] = new
    return new


def _build_topics(paper_repo: PaperRepository,
                  topic_repo: TopicRepository,
                  stats: dict[str, Any]) -> None:
    papers = paper_repo.all()
    docs: list[tuple[int, str]] = []
    for p in papers:
        if not p.id:
            continue
        text = " ".join([
            p.title or "",
            p.abstract or "",
            " ".join(p.keywords or []),
            " ".join(p.mesh_terms or []),
        ]).strip()
        if text:
            docs.append((p.id, text))
    topics_data, links_with_idx = fit_topics(docs)
    if not topics_data:
        stats["topics"] = 0
        return
    topic_models = [Topic(name=t["name"], keywords=t["keywords"], paper_count=t["paper_count"])
                    for t in topics_data]
    # сначала вставляем темы, чтобы получить id
    topic_repo.replace_all(topic_models, [])
    db_topics = topic_repo.list_all()
    # Сохраняем мапу idx → topic_id (нужно сопоставить по порядку из replace_all)
    # replace_all присваивает id в порядке вставки; но list_all возвращает по paper_count desc.
    # Чтобы избежать рассогласования, перевставим вместе со ссылками:
    topic_repo.replace_all(topic_models, [])
    db_topics = topic_repo.list_all()
    # Сопоставление по name (имя уникально для KMeans клайстеров с разными топ-3 терминами)
    name_to_id: dict[str, int] = {}
    for t in db_topics:
        if t.id is not None:
            name_to_id.setdefault(t.name, t.id)
    paper_topic_links: list[tuple[int, int, float]] = []
    for paper_id, idx, score in links_with_idx:
        if idx >= len(topics_data):
            continue
        topic_name = topics_data[idx]["name"]
        topic_id = name_to_id.get(topic_name)
        if topic_id is not None:
            paper_topic_links.append((paper_id, topic_id, score))
    topic_repo.replace_all(topic_models, paper_topic_links)
    stats["topics"] = len(topics_data)


def _build_graph(paper_repo: PaperRepository, extractions_by_paper: dict[int, Extraction],
                 edge_repo: KnowledgeEdgeRepository, settings: Settings,
                 stats: dict[str, Any]) -> None:
    papers = paper_repo.all()
    g, edges = build_knowledge_graph(papers, extractions_by_paper)
    edge_repo.clear()
    for e in edges:
        edge_repo.add(e)
    out_dir = settings.reports_dir() / "graphs"
    export_graphml(g, out_dir / "knowledge_graph.graphml")
    export_json(g, out_dir / "knowledge_graph.json")
    export_markdown_summary(g, out_dir / "knowledge_graph.md")
    stats["graph_nodes"] = g.number_of_nodes()
    stats["graph_edges"] = g.number_of_edges()


def _update_claim_ledger(paper_repo: PaperRepository, claim_repo: ClaimRepository,
                         stats: dict[str, Any]) -> None:
    papers = paper_repo.all()
    added = 0
    for p in papers:
        if not p.id or not p.abstract:
            continue
        candidates = extract_claim_candidates(p.abstract, max_claims=2)
        for cand in candidates:
            claim_id = claim_repo.add(
                claim=__claim_for(cand["text"], uncertain=cand["uncertain"]),
                sources=[__claim_source_for(p.id)],
            )
            if claim_id:
                added += 1
    stats["claims_added"] = added


def __claim_for(text: str, uncertain: bool):
    from orl_litgraph.models.claim import Claim, ClaimStatus
    status = ClaimStatus.HYPOTHESIS if uncertain else ClaimStatus.WEAKLY_SUPPORTED
    return Claim(claim_text=text, status=status, evidence_strength=0.3 if uncertain else 0.5)


def __claim_source_for(paper_id: int):
    from orl_litgraph.models.claim import ClaimSource
    return ClaimSource(claim_id=0, paper_id=paper_id, support_type="supports", confidence=0.5)


def run_pipeline(settings: Settings) -> dict[str, Any]:
    """Главный orchestrator. Не падает, если один источник упал."""
    db = Database(settings.sqlite_path())
    db.connect()
    ensure_schema(db)

    paper_repo = PaperRepository(db)
    chunk_repo = ChunkRepository(db)
    extraction_repo = ExtractionRepository(db)
    topic_repo = TopicRepository(db)
    edge_repo = KnowledgeEdgeRepository(db)
    claim_repo = ClaimRepository(db)
    job_repo = JobRepository(db)
    report_repo = ReportRepository(db)
    source_events = SourceEventRepository(db)

    job_id = job_repo.start("run_once")
    stats: dict[str, Any] = {}
    new_papers: list[Paper] = []
    error_msg: str | None = None
    status = "ok"
    try:
        new_papers.extend(_ingest_pubmed(settings, paper_repo, chunk_repo, source_events, stats))
        try:
            _ingest_pmc(settings, paper_repo, chunk_repo, source_events, stats)
        except Exception as exc:  # noqa: BLE001
            log.warning("PMC stage failed: %s", exc)
            source_events.log("pmc", "error", {"error": str(exc)})
        try:
            _ingest_elibrary(settings, paper_repo, chunk_repo, source_events, stats)
        except Exception as exc:  # noqa: BLE001
            log.warning("eLibrary stage failed: %s", exc)
            source_events.log("elibrary", "error", {"error": str(exc)})
        try:
            _ingest_manual_pdf(settings, paper_repo, chunk_repo, source_events, stats)
        except Exception as exc:  # noqa: BLE001
            log.warning("manual_pdf stage failed: %s", exc)
            source_events.log("manual_pdf", "error", {"error": str(exc)})

        all_papers = paper_repo.all()
        stats["total_papers"] = len(all_papers)
        stats["total_chunks"] = chunk_repo.count()

        # Извлечения
        extractions_by_paper = _process_extractions(all_papers, extraction_repo)

        # Topics
        try:
            _build_topics(paper_repo, topic_repo, stats)
        except Exception as exc:  # noqa: BLE001
            log.warning("topic modeling failed: %s", exc)
            source_events.log("topic_modeling", "error", {"error": str(exc)})

        # Index
        retriever = Retriever(settings, chunk_repo)
        stats["index_items"] = retriever.rebuild()

        # Graph
        try:
            _build_graph(paper_repo, extractions_by_paper, edge_repo, settings, stats)
        except Exception as exc:  # noqa: BLE001
            log.warning("graph build failed: %s", exc)
            source_events.log("graph", "error", {"error": str(exc)})

        # Claim ledger
        try:
            _update_claim_ledger(paper_repo, claim_repo, stats)
        except Exception as exc:  # noqa: BLE001
            log.warning("claim ledger failed: %s", exc)
            source_events.log("claim_ledger", "error", {"error": str(exc)})

        # Reports
        try:
            daily = generate_daily_report(settings.reports_dir() / "daily", new_papers, stats)
            report_repo.add(__report("daily", "Daily report", str(daily)))
        except Exception as exc:  # noqa: BLE001
            log.warning("daily report failed: %s", exc)

        try:
            trend = generate_trend_report(
                settings.reports_dir() / "trend_maps", all_papers,
                min_sources=settings.analysis.min_sources_for_trend,
            )
            if trend:
                report_repo.add(__report("trend", "Trend report", str(trend)))
        except Exception as exc:  # noqa: BLE001
            log.warning("trend report failed: %s", exc)

    except Exception as exc:  # noqa: BLE001
        status = "failed"
        error_msg = str(exc)
        log.exception("run_pipeline crashed: %s", exc)
    finally:
        job_repo.finish(job_id, status=status, error=error_msg, stats=stats)
    return {"job_id": job_id, "status": status, "stats": stats, "error": error_msg}


def __report(report_type: str, title: str, path: str):
    from orl_litgraph.models.report import Report
    return Report(report_type=report_type, title=title, path=path)
