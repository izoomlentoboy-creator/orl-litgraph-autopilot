from __future__ import annotations

from orl_litgraph.models.paper import Paper
from orl_litgraph.storage.database import Database
from orl_litgraph.storage.migrations import ensure_schema
from orl_litgraph.storage.repositories import (
    ChunkRepository,
    JobRepository,
    PaperRepository,
)


def test_database_init_and_schema(tmp_db_path):
    db = Database(tmp_db_path)
    db.connect()
    ensure_schema(db)
    assert db.schema_version() == "1"
    db.close()


def test_paper_upsert_and_dedup(tmp_db_path):
    db = Database(tmp_db_path)
    db.connect()
    ensure_schema(db)
    repo = PaperRepository(db)

    p = Paper(source="pubmed", pmid="11111111", title="CRS pilot",
              abstract="abstract", year=2024)
    pid1 = repo.upsert(p)
    assert pid1 > 0

    # Тот же PMID — должен апдейтить, не плодить дубль
    p2 = Paper(source="pubmed", pmid="11111111", title="CRS pilot",
               abstract="updated abstract", year=2024)
    pid2 = repo.upsert(p2)
    assert pid1 == pid2
    assert repo.count() == 1

    fetched = repo.get(pid1)
    assert fetched is not None
    assert fetched.abstract == "updated abstract"


def test_chunk_replace(tmp_db_path):
    db = Database(tmp_db_path)
    db.connect()
    ensure_schema(db)
    paper_repo = PaperRepository(db)
    chunk_repo = ChunkRepository(db)

    p = Paper(source="manual_pdf", title="Local doc")
    pid = paper_repo.upsert(p)

    from orl_litgraph.models.paper import PaperChunk
    chunks = [
        PaperChunk(paper_id=pid, chunk_index=0, section="abstract", text="part one", char_count=8),
        PaperChunk(paper_id=pid, chunk_index=1, section="body", text="part two", char_count=8),
    ]
    chunk_repo.replace_for_paper(pid, chunks)
    assert chunk_repo.count() == 2

    chunk_repo.replace_for_paper(pid, chunks[:1])
    assert chunk_repo.count() == 1


def test_job_lifecycle(tmp_db_path):
    db = Database(tmp_db_path)
    db.connect()
    ensure_schema(db)
    repo = JobRepository(db)
    job_id = repo.start("test")
    repo.finish(job_id, status="ok", stats={"x": 1})
    last = repo.latest()
    assert last is not None
    assert last["status"] == "ok"
