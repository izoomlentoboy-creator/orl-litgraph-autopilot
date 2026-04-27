from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class ClaimStatus(StrEnum):
    SUPPORTED = "supported"
    WEAKLY_SUPPORTED = "weakly_supported"
    HYPOTHESIS = "hypothesis"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NEEDS_MANUAL_REVIEW = "needs_manual_review"


class Claim(BaseModel):
    id: int | None = None
    claim_text: str
    claim_type: str = "general"
    status: ClaimStatus = ClaimStatus.NEEDS_MANUAL_REVIEW
    evidence_strength: float = 0.0
    created_at: datetime | None = None


class ClaimSource(BaseModel):
    claim_id: int
    paper_id: int
    chunk_id: int | None = None
    support_type: str = "supports"
    confidence: float = 0.5
