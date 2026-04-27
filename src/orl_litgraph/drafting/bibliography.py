"""Форматирование списка литературы. Только реальные данные из локальной БД."""

from __future__ import annotations

from orl_litgraph.models.paper import Paper


def _format_authors(authors: list[str]) -> str:
    if not authors:
        return "Авторы не указаны"
    if len(authors) <= 3:
        return ", ".join(authors)
    return ", ".join(authors[:3]) + ", et al."


def format_reference(idx: int, paper: Paper) -> str:
    parts: list[str] = [f"{idx}. {_format_authors(paper.authors)}."]
    parts.append(f" {paper.title}.")
    if paper.journal:
        parts.append(f" {paper.journal}.")
    if paper.year:
        parts.append(f" {paper.year}.")
    if paper.doi:
        parts.append(f" DOI: {paper.doi}.")
    if paper.pmid:
        parts.append(f" PMID: {paper.pmid}.")
    if paper.pmcid:
        parts.append(f" PMCID: {paper.pmcid}.")
    if paper.url and not paper.doi and not paper.pmid:
        parts.append(f" URL: {paper.url}.")
    parts.append(f" [source={paper.source}]")
    return "".join(parts)


def format_bibliography(papers: list[Paper]) -> str:
    if not papers:
        return "_Источников из локальной базы не найдено._"
    lines: list[str] = []
    for i, p in enumerate(papers, start=1):
        lines.append(format_reference(i, p))
    return "\n".join(lines)
