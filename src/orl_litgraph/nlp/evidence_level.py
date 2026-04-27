"""Консервативная оценка уровня доказательности."""

from __future__ import annotations

from orl_litgraph.nlp.classifiers import EVIDENCE_RULES


def estimate_evidence_level(title: str | None, abstract: str | None, study_type: str | None = None) -> str:
    """Возвращает один из: high, moderate, low, very_low, unknown.

    Намеренно консервативно: при сомнениях возвращаем 'unknown'.
    """
    blob = " ".join([title or "", abstract or ""]).lower()
    if study_type in {"systematic_review", "meta_analysis", "randomized_trial"}:
        return "high"
    if study_type == "cohort":
        return "moderate"
    if study_type in {"case_control", "cross_sectional", "diagnostic_accuracy"}:
        return "low"
    if study_type in {"case_report", "technical_note"}:
        return "very_low"
    if not blob.strip():
        return "unknown"
    for level, kws in EVIDENCE_RULES:
        for kw in kws:
            if kw in blob:
                return level
    return "unknown"
