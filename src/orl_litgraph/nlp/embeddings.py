"""Опциональные эмбеддинги через sentence-transformers."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

log = logging.getLogger(__name__)


class EmbeddingProvider:
    """Базовый интерфейс."""

    name = "base"

    def encode(self, texts: list[str]) -> np.ndarray:  # pragma: no cover - abstract
        raise NotImplementedError


class NullEmbeddingProvider(EmbeddingProvider):
    """Эмбеддинги недоступны — возвращает пустой массив."""

    name = "none"

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.zeros((len(texts), 0))


class SentenceTransformerProvider(EmbeddingProvider):
    name = "sentence-transformers"

    def __init__(self, model_name: str, batch_size: int = 16) -> None:
        from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]

        self.model: Any = SentenceTransformer(model_name)
        self.batch_size = batch_size

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 0))
        emb = self.model.encode(
            texts,
            batch_size=self.batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return emb


def make_provider(provider: str, model_name: str, batch_size: int = 16) -> EmbeddingProvider:
    if provider == "none":
        return NullEmbeddingProvider()
    if provider in {"auto", "sentence-transformers"}:
        try:
            return SentenceTransformerProvider(model_name=model_name, batch_size=batch_size)
        except Exception as exc:  # noqa: BLE001
            log.info("sentence-transformers недоступен (%s). Используем TF-IDF fallback.", exc)
            return NullEmbeddingProvider()
    return NullEmbeddingProvider()
