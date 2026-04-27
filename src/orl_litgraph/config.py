"""Загрузка и валидация конфигурации проекта."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - dotenv опционален
    def load_dotenv(*_args: Any, **_kwargs: Any) -> bool:
        return False


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SETTINGS_PATH = PROJECT_ROOT / "config" / "settings.yml"
DEFAULT_QUERIES_PATH = PROJECT_ROOT / "config" / "queries.yml"
DEFAULT_TEMPLATES_PATH = PROJECT_ROOT / "config" / "article_templates.yml"


class AppConfig(BaseModel):
    name: str = "ORL-LitGraph Autopilot"
    language: str = "ru"


class StorageConfig(BaseModel):
    max_cache_gb: float = 20
    max_pdf_cache_gb: float = 8
    delete_raw_pdfs_after_extraction: bool = True
    sqlite_path: str = "data/db/orl_litgraph.sqlite"
    vector_index_dir: str = "data/vector_index"


class PubMedConfig(BaseModel):
    email: str = ""
    api_key: str = ""
    tool: str = "orl-litgraph-autopilot"
    retmax_per_query: int = 30
    days_back: int = 7
    max_requests_per_second_without_key: float = 2.0
    max_requests_per_second_with_key: float = 8.0
    timeout_sec: int = 30
    retries: int = 3


class PMCConfig(BaseModel):
    download_full_text: bool = True
    only_open_access: bool = True
    max_full_texts_per_run: int = 10


class ELibraryConfig(BaseModel):
    mode: str = "local_import_only"
    inbox_dir: str = "data/inbox/elibrary"


class ManualPDFConfig(BaseModel):
    inbox_dir: str = "data/inbox/manual_pdf"


class SearchConfig(BaseModel):
    backend: str = "auto"
    fallback_backend: str = "tfidf"


class EmbeddingsConfig(BaseModel):
    provider: str = "auto"
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    batch_size: int = 16


class AnalysisConfig(BaseModel):
    min_sources_for_article: int = 12
    min_sources_for_trend: int = 8
    include_english_abstracts: bool = True
    default_focus_area: str = "otorhinolaryngology"


class AutomationConfig(BaseModel):
    enabled: bool = True
    daily_run_hour: int = 3
    weekly_report_day: str = "sunday"


class SafetyConfig(BaseModel):
    require_citations: bool = True
    forbid_fake_references: bool = True
    medical_disclaimer: bool = True
    draft_only: bool = True
    require_claim_ledger: bool = True
    forbid_clinical_advice: bool = True


class LLMConfig(BaseModel):
    enabled: bool = False
    backend: str = "template_only"
    model: str = ""
    endpoint: str = ""


class Settings(BaseModel):
    app: AppConfig = Field(default_factory=AppConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    pubmed: PubMedConfig = Field(default_factory=PubMedConfig)
    pmc: PMCConfig = Field(default_factory=PMCConfig)
    elibrary: ELibraryConfig = Field(default_factory=ELibraryConfig)
    manual_pdf: ManualPDFConfig = Field(default_factory=ManualPDFConfig)
    search: SearchConfig = Field(default_factory=SearchConfig)
    embeddings: EmbeddingsConfig = Field(default_factory=EmbeddingsConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    automation: AutomationConfig = Field(default_factory=AutomationConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)

    project_root: Path = Field(default_factory=lambda: PROJECT_ROOT)

    def sqlite_path(self) -> Path:
        return (self.project_root / self.storage.sqlite_path).resolve()

    def vector_index_dir(self) -> Path:
        return (self.project_root / self.storage.vector_index_dir).resolve()

    def elibrary_inbox(self) -> Path:
        return (self.project_root / self.elibrary.inbox_dir).resolve()

    def manual_pdf_inbox(self) -> Path:
        return (self.project_root / self.manual_pdf.inbox_dir).resolve()

    def reports_dir(self) -> Path:
        return (self.project_root / "reports").resolve()

    def logs_dir(self) -> Path:
        return (self.project_root / "logs").resolve()

    def cache_dir(self) -> Path:
        return (self.project_root / "data" / "cache").resolve()


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        return {}
    return data


def _apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    """Накладывает переменные окружения поверх settings."""
    pubmed = data.setdefault("pubmed", {})
    if not pubmed.get("email"):
        env_email = os.getenv("NCBI_EMAIL", "").strip()
        if env_email:
            pubmed["email"] = env_email
    if not pubmed.get("api_key"):
        env_key = os.getenv("NCBI_API_KEY", "").strip()
        if env_key:
            pubmed["api_key"] = env_key
    return data


@lru_cache(maxsize=1)
def get_settings(settings_path: str | None = None) -> Settings:
    """Загружает settings.yml + .env. Кешируется."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    path = Path(settings_path) if settings_path else DEFAULT_SETTINGS_PATH
    raw = _load_yaml(path)
    raw = _apply_env_overrides(raw)
    settings = Settings(**raw)
    settings.project_root = PROJECT_ROOT
    return settings


def reload_settings(settings_path: str | None = None) -> Settings:
    get_settings.cache_clear()
    return get_settings(settings_path)


def load_queries(path: Path | str | None = None) -> list[dict[str, str]]:
    p = Path(path) if path else DEFAULT_QUERIES_PATH
    data = _load_yaml(p)
    queries = data.get("queries", [])
    if not isinstance(queries, list):
        return []
    out: list[dict[str, str]] = []
    for q in queries:
        if isinstance(q, dict) and "query" in q:
            out.append({"name": q.get("name") or q["query"], "query": q["query"]})
    return out


def load_templates(path: Path | str | None = None) -> dict[str, Any]:
    p = Path(path) if path else DEFAULT_TEMPLATES_PATH
    data = _load_yaml(p)
    return data.get("templates", {}) if isinstance(data, dict) else {}
