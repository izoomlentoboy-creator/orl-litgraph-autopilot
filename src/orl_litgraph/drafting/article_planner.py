"""Планировщик статьи: выбирает шаблон и собирает источники."""

from __future__ import annotations

from dataclasses import dataclass, field

from orl_litgraph.models.paper import Paper
from orl_litgraph.rag.retriever import RetrievalResult


@dataclass
class ArticlePlan:
    topic: str
    template_key: str
    template_meta: dict
    paper_ids: list[int]
    hits: list[RetrievalResult] = field(default_factory=list)
    papers_by_id: dict[int, Paper] = field(default_factory=dict)


def plan_article(
    topic: str,
    template_key: str,
    template_meta: dict,
    hits: list[RetrievalResult],
    papers_by_id: dict[int, Paper],
) -> ArticlePlan:
    paper_ids: list[int] = []
    seen: set[int] = set()
    for h in hits:
        if h.paper_id in seen:
            continue
        seen.add(h.paper_id)
        if h.paper_id in papers_by_id:
            paper_ids.append(h.paper_id)
    return ArticlePlan(
        topic=topic,
        template_key=template_key,
        template_meta=template_meta,
        paper_ids=paper_ids,
        hits=hits,
        papers_by_id=papers_by_id,
    )
