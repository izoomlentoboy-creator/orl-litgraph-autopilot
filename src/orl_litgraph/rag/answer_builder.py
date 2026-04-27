"""Сбор ответа из retrieved-чанков. По умолчанию — без LLM, шаблонный."""

from __future__ import annotations

from orl_litgraph.models.paper import Paper
from orl_litgraph.rag.retriever import RetrievalResult


def build_answer(query: str, hits: list[RetrievalResult], papers_by_id: dict[int, Paper]) -> str:
    if not hits:
        return f"Данных недостаточно для ответа на запрос: «{query}»."

    lines: list[str] = []
    lines.append(f"# Сводка по запросу: {query}\n")
    lines.append(f"Найдено фрагментов: {len(hits)}\n")

    seen_papers: set[int] = set()
    for h in hits:
        paper = papers_by_id.get(h.paper_id)
        if paper is None:
            continue
        if paper.id in seen_papers:
            continue
        seen_papers.add(int(paper.id))
        ref_id = (
            f"PMID:{paper.pmid}" if paper.pmid
            else f"PMCID:{paper.pmcid}" if paper.pmcid
            else f"DOI:{paper.doi}" if paper.doi
            else f"local:{paper.id}"
        )
        snippet = (h.text or "")[:280].replace("\n", " ")
        lines.append(f"- **{paper.title}** ({paper.year or 'год неизв.'}, {paper.source})")
        lines.append(f"  - {ref_id}; relevance={h.score:.3f}; section={h.section or '-'}")
        lines.append(f"  - {snippet}…")
    lines.append("")
    lines.append("> Все цитируемые фрагменты — из локальной базы. "
                 "Внешние источники не добавлялись.")
    return "\n".join(lines)
