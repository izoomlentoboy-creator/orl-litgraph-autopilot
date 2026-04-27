"""TF-IDF поиск по чанкам с использованием sklearn."""

from __future__ import annotations

import logging
import pickle
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

log = logging.getLogger(__name__)


@dataclass
class SearchHit:
    chunk_id: int
    paper_id: int
    score: float
    text: str
    section: str | None = None


class TfidfSearchBackend:
    """Простой TF-IDF индекс. Хранит матрицу + список chunk_id/paper_id."""

    name = "tfidf"

    def __init__(self) -> None:
        self.vectorizer: TfidfVectorizer | None = None
        self.matrix = None
        self.chunk_ids: list[int] = []
        self.paper_ids: list[int] = []
        self.sections: list[str | None] = []
        self.texts: list[str] = []

    def build(self, items: list[tuple[int, int, str | None, str]]) -> None:
        """items: (chunk_id, paper_id, section, text)."""
        if not items:
            self.vectorizer = None
            self.matrix = None
            self.chunk_ids = []
            self.paper_ids = []
            self.sections = []
            self.texts = []
            return
        self.chunk_ids = [it[0] for it in items]
        self.paper_ids = [it[1] for it in items]
        self.sections = [it[2] for it in items]
        self.texts = [it[3] for it in items]

        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=1,
            max_df=0.95,
            lowercase=True,
            sublinear_tf=True,
            strip_accents="unicode",
        )
        self.matrix = self.vectorizer.fit_transform(self.texts)

    def query(self, text: str, top_k: int = 10) -> list[SearchHit]:
        if not self.vectorizer or self.matrix is None or not self.texts:
            return []
        vec = self.vectorizer.transform([text])
        sims = cosine_similarity(vec, self.matrix).ravel()
        if sims.size == 0:
            return []
        idx = np.argsort(-sims)[:top_k]
        out: list[SearchHit] = []
        for i in idx:
            score = float(sims[i])
            if score <= 0:
                continue
            out.append(
                SearchHit(
                    chunk_id=int(self.chunk_ids[i]),
                    paper_id=int(self.paper_ids[i]),
                    score=score,
                    text=self.texts[i],
                    section=self.sections[i],
                )
            )
        return out

    def save(self, dir_path: Path | str) -> None:
        d = Path(dir_path)
        d.mkdir(parents=True, exist_ok=True)
        with (d / "tfidf.pkl").open("wb") as fh:
            pickle.dump(
                {
                    "vectorizer": self.vectorizer,
                    "matrix": self.matrix,
                    "chunk_ids": self.chunk_ids,
                    "paper_ids": self.paper_ids,
                    "sections": self.sections,
                    "texts": self.texts,
                },
                fh,
            )

    def load(self, dir_path: Path | str) -> bool:
        path = Path(dir_path) / "tfidf.pkl"
        if not path.exists():
            return False
        try:
            with path.open("rb") as fh:
                data = pickle.load(fh)
        except Exception as exc:  # noqa: BLE001
            log.warning("Не удалось загрузить TF-IDF индекс: %s", exc)
            return False
        self.vectorizer = data.get("vectorizer")
        self.matrix = data.get("matrix")
        self.chunk_ids = data.get("chunk_ids") or []
        self.paper_ids = data.get("paper_ids") or []
        self.sections = data.get("sections") or []
        self.texts = data.get("texts") or []
        return True
