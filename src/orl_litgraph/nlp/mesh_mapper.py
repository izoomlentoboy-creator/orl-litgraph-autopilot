"""Простой mapper MeSH → дисциплина (используется для графа)."""

from __future__ import annotations

ENT_MESH_PREFIXES = (
    "Otorhinolaryngolog",
    "Nose",
    "Ear",
    "Larynx",
    "Pharynx",
    "Sinusit",
    "Rhinit",
    "Otitis",
    "Hearing",
    "Vestibul",
)


def is_ent_mesh(term: str) -> bool:
    if not term:
        return False
    return any(term.lower().startswith(p.lower()) for p in ENT_MESH_PREFIXES)


def filter_ent_mesh(terms: list[str]) -> list[str]:
    return [t for t in terms or [] if is_ent_mesh(t)]
