from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class Report(BaseModel):
    id: int | None = None
    report_type: str
    title: str
    path: str
    created_at: datetime | None = None
    source_paper_ids: list[int] = Field(default_factory=list)
