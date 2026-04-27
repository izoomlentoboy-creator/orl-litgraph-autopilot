from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class Topic(BaseModel):
    id: int | None = None
    name: str
    description: str | None = None
    keywords: list[str] = Field(default_factory=list)
    paper_count: int = 0
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None


class KnowledgeEdge(BaseModel):
    id: int | None = None
    source_node: str
    source_type: str
    relation: str
    target_node: str
    target_type: str
    paper_id: int | None = None
    confidence: float = 0.5
    created_at: datetime | None = None
