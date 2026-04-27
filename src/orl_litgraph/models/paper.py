from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class Paper(BaseModel):
    id: int | None = None
    source: str
    source_file: str | None = None
    pmid: str | None = None
    pmcid: str | None = None
    doi: str | None = None
    title: str
    abstract: str | None = None
    full_text_available: bool = False
    full_text_extracted: bool = False
    language: str | None = None
    journal: str | None = None
    publication_date: str | None = None
    year: int | None = None
    authors: list[str] = Field(default_factory=list)
    mesh_terms: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    url: str | None = None
    local_path: str | None = None
    license: str | None = None
    title_hash: str | None = None
    content_hash: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PaperChunk(BaseModel):
    id: int | None = None
    paper_id: int
    chunk_index: int
    section: str | None = None
    text: str
    token_count: int = 0
    char_count: int = 0
    embedding_ref: str | None = None
    created_at: datetime | None = None
