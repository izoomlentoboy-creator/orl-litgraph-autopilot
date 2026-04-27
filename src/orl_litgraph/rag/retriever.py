"""Retriever: TF-IDF поиск с возможностью подключения векторного бэкенда."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from orl_litgraph.config import Settings
from orl_litgraph.nlp.tfidf_search import SearchHit, TfidfSearchBackend
from orl_litgraph.storage.repositories import ChunkRepository

log = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    chunk_id: int
    paper_id: int
    text: str
    section: str | None
    score: float


class Retriever:
    def __init__(self, settings: Settings, chunk_repo: ChunkRepository) -> None:
        self.settings = settings
        self.chunk_repo = chunk_repo
        self.tfidf = TfidfSearchBackend()

    @property
    def index_dir(self) -> Path:
        return self.settings.vector_index_dir()

    def rebuild(self) -> int:
        chunks = self.chunk_repo.all()
        items = [
            (int(c.id), int(c.paper_id), c.section, c.text)
            for c in chunks
            if c.id is not None and c.text
        ]
        self.tfidf.build(items)
        self.tfidf.save(self.index_dir)
        return len(items)

    def load(self) -> bool:
        return self.tfidf.load(self.index_dir)

    def search(self, query: str, top_k: int = 10) -> list[RetrievalResult]:
        hits: list[SearchHit] = self.tfidf.query(query, top_k=top_k)
        return [
            RetrievalResult(
                chunk_id=h.chunk_id,
                paper_id=h.paper_id,
                text=h.text,
                section=h.section,
                score=h.score,
            )
            for h in hits
        ]
