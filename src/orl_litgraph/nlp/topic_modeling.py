"""Тематическое моделирование на TF-IDF + KMeans (без BERTopic)."""

from __future__ import annotations

import logging

from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer

log = logging.getLogger(__name__)

DEFAULT_STOPWORDS = "english"


def fit_topics(
    documents: list[tuple[int, str]],
    n_topics: int = 6,
    top_terms: int = 8,
    random_state: int = 42,
) -> tuple[list[dict], list[tuple[int, int, float]]]:
    """Возвращает (topics, paper_topic_links).

    documents: [(paper_id, text)]
    topics: [{"name", "keywords", "paper_count"}]
    paper_topic_links: [(paper_id, topic_index, score)]
    """
    if len(documents) < 3:
        return [], []
    paper_ids = [d[0] for d in documents]
    texts = [d[1] for d in documents]

    actual_topics = max(2, min(n_topics, max(2, len(documents) // 3)))
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        max_features=4000,
        min_df=1,
        max_df=0.9,
        stop_words=DEFAULT_STOPWORDS,
        lowercase=True,
        sublinear_tf=True,
    )
    try:
        X = vectorizer.fit_transform(texts)
    except ValueError as exc:
        log.info("Topic modeling: too little data (%s)", exc)
        return [], []

    if X.shape[0] < actual_topics:
        actual_topics = X.shape[0]

    km = KMeans(n_clusters=actual_topics, random_state=random_state, n_init="auto")
    labels = km.fit_predict(X)
    centers = km.cluster_centers_
    terms = vectorizer.get_feature_names_out()

    topics: list[dict] = []
    for k in range(actual_topics):
        order = centers[k].argsort()[::-1][:top_terms]
        keywords = [terms[i] for i in order]
        cluster_size = int((labels == k).sum())
        topics.append(
            {
                "name": ", ".join(keywords[:3]) or f"topic-{k}",
                "keywords": keywords,
                "paper_count": cluster_size,
            }
        )

    links: list[tuple[int, int, float]] = []
    distances = km.transform(X)
    for i, paper_id in enumerate(paper_ids):
        topic_idx = int(labels[i])
        score = float(1.0 / (1.0 + distances[i, topic_idx]))
        links.append((paper_id, topic_idx, score))

    return topics, links
