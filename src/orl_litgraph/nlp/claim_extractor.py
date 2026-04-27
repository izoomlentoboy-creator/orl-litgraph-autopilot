"""Простое извлечение «утверждений» из аннотаций."""

from __future__ import annotations

import re

from orl_litgraph.utils.text import split_sentences

CLAIM_TRIGGERS = [
    r"\bwe\s+(?:found|show|demonstrate|propose)",
    r"\b(?:the\s+)?results?\s+(?:show|demonstrate|suggest|indicate)",
    r"\b(?:our|this)\s+(?:study|analysis|review)\s+(?:shows|demonstrates|suggests)",
    r"\bconclusion[s]?[:\s]",
    r"\bachiev(?:ed|es)\b.*\b(?:auc|accuracy|sensitivity|specificity)\b",
    r"\bwas associated with\b",
    r"\bпоказано|показали|выявлено|установлено|подтверждено\b",
]
CLAIM_RE = re.compile("|".join(CLAIM_TRIGGERS), flags=re.IGNORECASE)

UNCERTAINTY_MARKERS = [
    "may", "might", "could", "suggest", "appear", "seem", "preliminary",
    "вероятно", "возможно", "предварительн",
]


def extract_claim_candidates(text: str | None, max_claims: int = 5) -> list[dict]:
    if not text:
        return []
    sentences = split_sentences(text)
    out: list[dict] = []
    for s in sentences:
        if CLAIM_RE.search(s):
            low = s.lower()
            uncertain = any(mark in low for mark in UNCERTAINTY_MARKERS)
            out.append({"text": s.strip(), "uncertain": uncertain})
        if len(out) >= max_claims:
            break
    return out
