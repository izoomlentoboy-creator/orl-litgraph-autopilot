"""Абстракция над векторными хранилищами.

Реализован SimpleVectorStore (numpy-based). Хуки для chromadb/faiss оставлены опциональными.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)


@dataclass
class VectorHit:
    chunk_id: int
    paper_id: int
    score: float


class SimpleVectorStore:
    name = "simple"

    def __init__(self, dim: int = 0) -> None:
        self.dim = dim
        self.matrix: np.ndarray | None = None
        self.chunk_ids: list[int] = []
        self.paper_ids: list[int] = []

    def build(self, items: list[tuple[int, int, np.ndarray]]) -> None:
        if not items:
            self.matrix = None
            self.chunk_ids = []
            self.paper_ids = []
            return
        self.chunk_ids = [it[0] for it in items]
        self.paper_ids = [it[1] for it in items]
        vectors = np.vstack([it[2] for it in items])
        # L2 normalize
        norms = np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-12
        self.matrix = vectors / norms
        self.dim = self.matrix.shape[1]

    def query(self, vec: np.ndarray, top_k: int = 10) -> list[VectorHit]:
        if self.matrix is None or self.matrix.size == 0:
            return []
        v = vec.reshape(1, -1)
        n = np.linalg.norm(v) + 1e-12
        v = v / n
        sims = (self.matrix @ v.T).ravel()
        idx = np.argsort(-sims)[:top_k]
        return [
            VectorHit(
                chunk_id=int(self.chunk_ids[i]),
                paper_id=int(self.paper_ids[i]),
                score=float(sims[i]),
            )
            for i in idx
        ]

    def save(self, dir_path: Path | str) -> None:
        d = Path(dir_path)
        d.mkdir(parents=True, exist_ok=True)
        if self.matrix is None:
            return
        np.savez(
            d / "vector_store.npz",
            matrix=self.matrix,
            chunk_ids=np.array(self.chunk_ids, dtype=np.int64),
            paper_ids=np.array(self.paper_ids, dtype=np.int64),
        )

    def load(self, dir_path: Path | str) -> bool:
        path = Path(dir_path) / "vector_store.npz"
        if not path.exists():
            return False
        try:
            data = np.load(path, allow_pickle=False)
        except Exception as exc:  # noqa: BLE001
            log.warning("Не удалось загрузить vector store: %s", exc)
            return False
        self.matrix = data["matrix"]
        self.chunk_ids = data["chunk_ids"].tolist()
        self.paper_ids = data["paper_ids"].tolist()
        self.dim = int(self.matrix.shape[1]) if self.matrix.size > 0 else 0
        return True
