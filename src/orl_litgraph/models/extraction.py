from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class Extraction(BaseModel):
    id: int | None = None
    paper_id: int
    disease_area: str | None = None
    ent_subfield: str | None = None
    study_type: str | None = None
    population: str | None = None
    intervention: str | None = None
    comparator: str | None = None
    outcomes: str | None = None
    ai_method: str | None = None
    dataset_size: str | None = None
    metrics: dict = Field(default_factory=dict)
    limitations: str | None = None
    evidence_level: str | None = None
    extraction_confidence: float = 0.0
    created_at: datetime | None = None
