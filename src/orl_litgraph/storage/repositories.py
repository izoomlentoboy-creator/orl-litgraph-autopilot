"""Репозитории — тонкий слой над SQLite."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from typing import Any

from orl_litgraph.models.claim import Claim, ClaimSource, ClaimStatus
from orl_litgraph.models.entities import KnowledgeEdge, Topic
from orl_litgraph.models.extraction import Extraction
from orl_litgraph.models.paper import Paper, PaperChunk
from orl_litgraph.models.report import Report
from orl_litgraph.storage.database import Database
from orl_litgraph.utils.dates import now_utc_iso
from orl_litgraph.utils.hashing import title_hash as compute_title_hash


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


def _json_dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _json_load(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (ValueError, TypeError):
        return default


class PaperRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def find_existing_id(self, paper: Paper) -> int | None:
        if paper.pmid:
            row = self.db.fetchone("SELECT id FROM papers WHERE pmid = ?", (paper.pmid,))
            if row:
                return int(row["id"])
        if paper.pmcid:
            row = self.db.fetchone("SELECT id FROM papers WHERE pmcid = ?", (paper.pmcid,))
            if row:
                return int(row["id"])
        if paper.doi:
            row = self.db.fetchone("SELECT id FROM papers WHERE doi = ?", (paper.doi,))
            if row:
                return int(row["id"])
        if paper.title_hash:
            row = self.db.fetchone(
                "SELECT id FROM papers WHERE title_hash = ?", (paper.title_hash,)
            )
            if row:
                return int(row["id"])
        return None

    def upsert(self, paper: Paper) -> int:
        if not paper.title_hash:
            paper.title_hash = compute_title_hash(paper.title)
        existing = self.find_existing_id(paper)
        now = now_utc_iso()
        if existing:
            self.db.execute(
                """UPDATE papers SET
                    source = COALESCE(?, source),
                    source_file = COALESCE(?, source_file),
                    pmid = COALESCE(?, pmid),
                    pmcid = COALESCE(?, pmcid),
                    doi = COALESCE(?, doi),
                    abstract = COALESCE(?, abstract),
                    full_text_available = MAX(full_text_available, ?),
                    full_text_extracted = MAX(full_text_extracted, ?),
                    language = COALESCE(?, language),
                    journal = COALESCE(?, journal),
                    publication_date = COALESCE(?, publication_date),
                    year = COALESCE(?, year),
                    authors_json = COALESCE(?, authors_json),
                    mesh_terms_json = COALESCE(?, mesh_terms_json),
                    keywords_json = COALESCE(?, keywords_json),
                    url = COALESCE(?, url),
                    local_path = COALESCE(?, local_path),
                    license = COALESCE(?, license),
                    content_hash = COALESCE(?, content_hash),
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    paper.source,
                    paper.source_file,
                    paper.pmid,
                    paper.pmcid,
                    paper.doi,
                    paper.abstract,
                    int(paper.full_text_available),
                    int(paper.full_text_extracted),
                    paper.language,
                    paper.journal,
                    paper.publication_date,
                    paper.year,
                    _json_dump(paper.authors) if paper.authors else None,
                    _json_dump(paper.mesh_terms) if paper.mesh_terms else None,
                    _json_dump(paper.keywords) if paper.keywords else None,
                    paper.url,
                    paper.local_path,
                    paper.license,
                    paper.content_hash,
                    now,
                    existing,
                ),
            )
            return existing
        cur = self.db.execute(
            """INSERT INTO papers (
                source, source_file, pmid, pmcid, doi, title, abstract,
                full_text_available, full_text_extracted, language, journal,
                publication_date, year, authors_json, mesh_terms_json,
                keywords_json, url, local_path, license, title_hash, content_hash,
                created_at, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                paper.source,
                paper.source_file,
                paper.pmid,
                paper.pmcid,
                paper.doi,
                paper.title,
                paper.abstract,
                int(paper.full_text_available),
                int(paper.full_text_extracted),
                paper.language,
                paper.journal,
                paper.publication_date,
                paper.year,
                _json_dump(paper.authors),
                _json_dump(paper.mesh_terms),
                _json_dump(paper.keywords),
                paper.url,
                paper.local_path,
                paper.license,
                paper.title_hash,
                paper.content_hash,
                now,
                now,
            ),
        )
        return int(cur.lastrowid)

    def get(self, paper_id: int) -> Paper | None:
        row = self.db.fetchone("SELECT * FROM papers WHERE id = ?", (paper_id,))
        if not row:
            return None
        return self._row_to_paper(row)

    def get_many(self, paper_ids: Iterable[int]) -> list[Paper]:
        ids = list(paper_ids)
        if not ids:
            return []
        placeholders = ",".join("?" * len(ids))
        rows = self.db.fetchall(f"SELECT * FROM papers WHERE id IN ({placeholders})", tuple(ids))
        return [self._row_to_paper(r) for r in rows]

    def list_recent(self, limit: int = 100) -> list[Paper]:
        rows = self.db.fetchall(
            "SELECT * FROM papers ORDER BY COALESCE(updated_at, created_at) DESC LIMIT ?",
            (limit,),
        )
        return [self._row_to_paper(r) for r in rows]

    def list_by_source(self, source: str, limit: int = 1000) -> list[Paper]:
        rows = self.db.fetchall(
            "SELECT * FROM papers WHERE source = ? ORDER BY id DESC LIMIT ?",
            (source, limit),
        )
        return [self._row_to_paper(r) for r in rows]

    def count(self) -> int:
        row = self.db.fetchone("SELECT COUNT(*) AS c FROM papers")
        return int(row["c"]) if row else 0

    def count_by_source(self) -> dict[str, int]:
        rows = self.db.fetchall("SELECT source, COUNT(*) AS c FROM papers GROUP BY source")
        return {r["source"]: int(r["c"]) for r in rows}

    def all(self) -> list[Paper]:
        rows = self.db.fetchall("SELECT * FROM papers ORDER BY id ASC")
        return [self._row_to_paper(r) for r in rows]

    def _row_to_paper(self, row: sqlite3.Row) -> Paper:
        d = _row_to_dict(row) or {}
        return Paper(
            id=d.get("id"),
            source=d.get("source") or "unknown",
            source_file=d.get("source_file"),
            pmid=d.get("pmid"),
            pmcid=d.get("pmcid"),
            doi=d.get("doi"),
            title=d.get("title") or "(без названия)",
            abstract=d.get("abstract"),
            full_text_available=bool(d.get("full_text_available") or 0),
            full_text_extracted=bool(d.get("full_text_extracted") or 0),
            language=d.get("language"),
            journal=d.get("journal"),
            publication_date=d.get("publication_date"),
            year=d.get("year"),
            authors=_json_load(d.get("authors_json"), []),
            mesh_terms=_json_load(d.get("mesh_terms_json"), []),
            keywords=_json_load(d.get("keywords_json"), []),
            url=d.get("url"),
            local_path=d.get("local_path"),
            license=d.get("license"),
            title_hash=d.get("title_hash"),
            content_hash=d.get("content_hash"),
        )


class ChunkRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def replace_for_paper(self, paper_id: int, chunks: list[PaperChunk]) -> list[int]:
        self.db.execute("DELETE FROM paper_chunks WHERE paper_id = ?", (paper_id,))
        ids: list[int] = []
        for ch in chunks:
            cur = self.db.execute(
                """INSERT INTO paper_chunks (paper_id, chunk_index, section, text,
                    token_count, char_count, embedding_ref, created_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (
                    paper_id,
                    ch.chunk_index,
                    ch.section,
                    ch.text,
                    ch.token_count,
                    ch.char_count,
                    ch.embedding_ref,
                    now_utc_iso(),
                ),
            )
            ids.append(int(cur.lastrowid))
        return ids

    def list_for_paper(self, paper_id: int) -> list[PaperChunk]:
        rows = self.db.fetchall(
            "SELECT * FROM paper_chunks WHERE paper_id = ? ORDER BY chunk_index",
            (paper_id,),
        )
        return [self._row_to_chunk(r) for r in rows]

    def all(self) -> list[PaperChunk]:
        rows = self.db.fetchall("SELECT * FROM paper_chunks ORDER BY id ASC")
        return [self._row_to_chunk(r) for r in rows]

    def count(self) -> int:
        row = self.db.fetchone("SELECT COUNT(*) AS c FROM paper_chunks")
        return int(row["c"]) if row else 0

    def _row_to_chunk(self, row: sqlite3.Row) -> PaperChunk:
        d = _row_to_dict(row) or {}
        return PaperChunk(
            id=d.get("id"),
            paper_id=int(d.get("paper_id") or 0),
            chunk_index=int(d.get("chunk_index") or 0),
            section=d.get("section"),
            text=d.get("text") or "",
            token_count=int(d.get("token_count") or 0),
            char_count=int(d.get("char_count") or 0),
            embedding_ref=d.get("embedding_ref"),
        )


class ExtractionRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def upsert(self, extraction: Extraction) -> int:
        existing = self.db.fetchone(
            "SELECT id FROM extractions WHERE paper_id = ?", (extraction.paper_id,)
        )
        metrics_json = _json_dump(extraction.metrics) if extraction.metrics else None
        now = now_utc_iso()
        if existing:
            self.db.execute(
                """UPDATE extractions SET
                    disease_area = ?, ent_subfield = ?, study_type = ?, population = ?,
                    intervention = ?, comparator = ?, outcomes = ?, ai_method = ?,
                    dataset_size = ?, metrics_json = ?, limitations = ?,
                    evidence_level = ?, extraction_confidence = ?
                   WHERE id = ?""",
                (
                    extraction.disease_area,
                    extraction.ent_subfield,
                    extraction.study_type,
                    extraction.population,
                    extraction.intervention,
                    extraction.comparator,
                    extraction.outcomes,
                    extraction.ai_method,
                    extraction.dataset_size,
                    metrics_json,
                    extraction.limitations,
                    extraction.evidence_level,
                    extraction.extraction_confidence,
                    int(existing["id"]),
                ),
            )
            return int(existing["id"])
        cur = self.db.execute(
            """INSERT INTO extractions (paper_id, disease_area, ent_subfield, study_type,
                population, intervention, comparator, outcomes, ai_method, dataset_size,
                metrics_json, limitations, evidence_level, extraction_confidence, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                extraction.paper_id,
                extraction.disease_area,
                extraction.ent_subfield,
                extraction.study_type,
                extraction.population,
                extraction.intervention,
                extraction.comparator,
                extraction.outcomes,
                extraction.ai_method,
                extraction.dataset_size,
                metrics_json,
                extraction.limitations,
                extraction.evidence_level,
                extraction.extraction_confidence,
                now,
            ),
        )
        return int(cur.lastrowid)

    def get_for_paper(self, paper_id: int) -> Extraction | None:
        row = self.db.fetchone("SELECT * FROM extractions WHERE paper_id = ?", (paper_id,))
        if not row:
            return None
        d = _row_to_dict(row) or {}
        return Extraction(
            id=d.get("id"),
            paper_id=int(d.get("paper_id") or 0),
            disease_area=d.get("disease_area"),
            ent_subfield=d.get("ent_subfield"),
            study_type=d.get("study_type"),
            population=d.get("population"),
            intervention=d.get("intervention"),
            comparator=d.get("comparator"),
            outcomes=d.get("outcomes"),
            ai_method=d.get("ai_method"),
            dataset_size=d.get("dataset_size"),
            metrics=_json_load(d.get("metrics_json"), {}),
            limitations=d.get("limitations"),
            evidence_level=d.get("evidence_level"),
            extraction_confidence=float(d.get("extraction_confidence") or 0.0),
        )

    def all(self) -> list[Extraction]:
        rows = self.db.fetchall("SELECT * FROM extractions")
        result: list[Extraction] = []
        for row in rows:
            d = _row_to_dict(row) or {}
            result.append(
                Extraction(
                    id=d.get("id"),
                    paper_id=int(d.get("paper_id") or 0),
                    disease_area=d.get("disease_area"),
                    ent_subfield=d.get("ent_subfield"),
                    study_type=d.get("study_type"),
                    population=d.get("population"),
                    intervention=d.get("intervention"),
                    comparator=d.get("comparator"),
                    outcomes=d.get("outcomes"),
                    ai_method=d.get("ai_method"),
                    dataset_size=d.get("dataset_size"),
                    metrics=_json_load(d.get("metrics_json"), {}),
                    limitations=d.get("limitations"),
                    evidence_level=d.get("evidence_level"),
                    extraction_confidence=float(d.get("extraction_confidence") or 0.0),
                )
            )
        return result


class TopicRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def replace_all(self, topics: list[Topic], paper_topic_links: list[tuple[int, int, float]]) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM paper_topics")
            conn.execute("DELETE FROM topics")
            for t in topics:
                cur = conn.execute(
                    """INSERT INTO topics (name, description, keywords_json, paper_count,
                        first_seen_at, last_seen_at)
                       VALUES (?,?,?,?,?,?)""",
                    (
                        t.name,
                        t.description,
                        _json_dump(t.keywords) if t.keywords else None,
                        t.paper_count,
                        now_utc_iso(),
                        now_utc_iso(),
                    ),
                )
                t.id = int(cur.lastrowid)
            for paper_id, topic_id, score in paper_topic_links:
                conn.execute(
                    "INSERT OR REPLACE INTO paper_topics(paper_id, topic_id, score) VALUES (?,?,?)",
                    (paper_id, topic_id, score),
                )

    def list_all(self) -> list[Topic]:
        rows = self.db.fetchall("SELECT * FROM topics ORDER BY paper_count DESC")
        return [
            Topic(
                id=r["id"],
                name=r["name"],
                description=r["description"],
                keywords=_json_load(r["keywords_json"], []),
                paper_count=int(r["paper_count"] or 0),
            )
            for r in rows
        ]

    def papers_for_topic(self, topic_id: int) -> list[int]:
        rows = self.db.fetchall(
            "SELECT paper_id FROM paper_topics WHERE topic_id = ?", (topic_id,)
        )
        return [int(r["paper_id"]) for r in rows]


class KnowledgeEdgeRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, edge: KnowledgeEdge) -> int:
        cur = self.db.execute(
            """INSERT INTO knowledge_edges (source_node, source_type, relation,
                target_node, target_type, paper_id, confidence, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                edge.source_node,
                edge.source_type,
                edge.relation,
                edge.target_node,
                edge.target_type,
                edge.paper_id,
                edge.confidence,
                now_utc_iso(),
            ),
        )
        return int(cur.lastrowid)

    def all(self) -> list[KnowledgeEdge]:
        rows = self.db.fetchall("SELECT * FROM knowledge_edges")
        return [
            KnowledgeEdge(
                id=r["id"],
                source_node=r["source_node"],
                source_type=r["source_type"],
                relation=r["relation"],
                target_node=r["target_node"],
                target_type=r["target_type"],
                paper_id=r["paper_id"],
                confidence=float(r["confidence"] or 0),
            )
            for r in rows
        ]

    def clear(self) -> None:
        self.db.execute("DELETE FROM knowledge_edges")


class ClaimRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, claim: Claim, sources: list[ClaimSource]) -> int:
        cur = self.db.execute(
            """INSERT INTO claims (claim_text, claim_type, status, evidence_strength, created_at)
               VALUES (?,?,?,?,?)""",
            (
                claim.claim_text,
                claim.claim_type,
                claim.status.value if isinstance(claim.status, ClaimStatus) else str(claim.status),
                claim.evidence_strength,
                now_utc_iso(),
            ),
        )
        claim_id = int(cur.lastrowid)
        for s in sources:
            self.db.execute(
                """INSERT OR REPLACE INTO claim_sources
                   (claim_id, paper_id, chunk_id, support_type, confidence)
                   VALUES (?,?,?,?,?)""",
                (claim_id, s.paper_id, s.chunk_id, s.support_type, s.confidence),
            )
        return claim_id

    def list_recent(self, limit: int = 100) -> list[Claim]:
        rows = self.db.fetchall(
            "SELECT * FROM claims ORDER BY id DESC LIMIT ?", (limit,)
        )
        result: list[Claim] = []
        for r in rows:
            try:
                status = ClaimStatus(r["status"])
            except ValueError:
                status = ClaimStatus.NEEDS_MANUAL_REVIEW
            result.append(
                Claim(
                    id=r["id"],
                    claim_text=r["claim_text"],
                    claim_type=r["claim_type"],
                    status=status,
                    evidence_strength=float(r["evidence_strength"] or 0),
                )
            )
        return result

    def sources_for_claim(self, claim_id: int) -> list[ClaimSource]:
        rows = self.db.fetchall(
            "SELECT * FROM claim_sources WHERE claim_id = ?", (claim_id,)
        )
        return [
            ClaimSource(
                claim_id=int(r["claim_id"]),
                paper_id=int(r["paper_id"]),
                chunk_id=r["chunk_id"],
                support_type=r["support_type"],
                confidence=float(r["confidence"] or 0),
            )
            for r in rows
        ]

    def count(self) -> int:
        row = self.db.fetchone("SELECT COUNT(*) AS c FROM claims")
        return int(row["c"]) if row else 0


class ReportRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, report: Report) -> int:
        cur = self.db.execute(
            """INSERT INTO reports (report_type, title, path, created_at, source_paper_ids_json)
               VALUES (?,?,?,?,?)""",
            (
                report.report_type,
                report.title,
                report.path,
                now_utc_iso(),
                _json_dump(report.source_paper_ids) if report.source_paper_ids else None,
            ),
        )
        return int(cur.lastrowid)

    def count(self) -> int:
        row = self.db.fetchone("SELECT COUNT(*) AS c FROM reports")
        return int(row["c"]) if row else 0

    def list_recent(self, limit: int = 20) -> list[Report]:
        rows = self.db.fetchall(
            "SELECT * FROM reports ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [
            Report(
                id=r["id"],
                report_type=r["report_type"],
                title=r["title"],
                path=r["path"],
                source_paper_ids=_json_load(r["source_paper_ids_json"], []),
            )
            for r in rows
        ]


class JobRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def start(self, name: str) -> int:
        cur = self.db.execute(
            "INSERT INTO jobs (job_name, status, started_at) VALUES (?,?,?)",
            (name, "running", now_utc_iso()),
        )
        return int(cur.lastrowid)

    def finish(self, job_id: int, status: str, error: str | None = None,
               stats: dict[str, Any] | None = None) -> None:
        self.db.execute(
            "UPDATE jobs SET status=?, finished_at=?, error=?, stats_json=? WHERE id=?",
            (status, now_utc_iso(), error, _json_dump(stats or {}), job_id),
        )

    def latest(self) -> dict[str, Any] | None:
        row = self.db.fetchone(
            "SELECT * FROM jobs ORDER BY id DESC LIMIT 1"
        )
        return _row_to_dict(row)

    def recent(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            "SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [dict(r) for r in rows]


class SourceEventRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def log(self, source: str, event_type: str, details: dict[str, Any] | None = None) -> int:
        cur = self.db.execute(
            "INSERT INTO source_events (source, event_type, details_json, created_at) VALUES (?,?,?,?)",
            (source, event_type, _json_dump(details or {}), now_utc_iso()),
        )
        return int(cur.lastrowid)

    def recent_errors(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            "SELECT * FROM source_events WHERE event_type='error' ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        return [dict(r) for r in rows]
