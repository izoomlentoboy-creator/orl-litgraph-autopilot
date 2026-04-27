"""Проверка готового черновика на наличие галлюцинированных ссылок."""

from __future__ import annotations

from orl_litgraph.models.paper import Paper
from orl_litgraph.rag.citation_guard import CitationGuard


class CitationChecker:
    def __init__(self, allowed_papers: list[Paper]) -> None:
        self.guard = CitationGuard(allowed_papers)

    def check(self, text: str) -> dict:
        violations = self.guard.find_violations(text)
        return {
            "ok": len(violations) == 0,
            "violations": violations,
            "violations_count": len(violations),
        }
