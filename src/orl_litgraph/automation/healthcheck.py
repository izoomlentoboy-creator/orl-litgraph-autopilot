"""Команда `doctor`. Не должна падать без интернета."""

from __future__ import annotations

import importlib
import platform
import shutil
import socket
import sys

from orl_litgraph.config import Settings
from orl_litgraph.storage.database import Database
from orl_litgraph.storage.repositories import (
    ChunkRepository,
    JobRepository,
    PaperRepository,
    ReportRepository,
    SourceEventRepository,
)
from orl_litgraph.utils.files import directory_size_bytes, disk_free_bytes, human_size

OPTIONAL_PACKAGES = [
    "sentence_transformers",
    "torch",
    "chromadb",
    "faiss",
    "duckdb",
    "fitz",  # pymupdf
]


def _check_optional() -> dict[str, bool]:
    out = {}
    for pkg in OPTIONAL_PACKAGES:
        try:
            importlib.import_module(pkg)
            out[pkg] = True
        except Exception:
            out[pkg] = False
    return out


def _check_pubmed_dns() -> bool:
    try:
        socket.create_connection(("eutils.ncbi.nlm.nih.gov", 443), timeout=2)
        return True
    except OSError:
        return False


def run_doctor(settings: Settings) -> dict:
    out: dict = {
        "ok": True,
        "warnings": [],
        "errors": [],
    }
    is_supported = sys.version_info >= (3, 11)
    out["python"] = {
        "version": sys.version.split()[0],
        "executable": sys.executable,
        "is_supported": is_supported,
    }
    if not is_supported:
        out["errors"].append(f"Требуется Python 3.11+, обнаружен {sys.version.split()[0]}")
        out["ok"] = False

    out["platform"] = {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
    }

    project_root = settings.project_root
    out["project_root"] = str(project_root)

    # Папки
    required_dirs = [
        project_root / "data" / "db",
        project_root / "data" / "cache",
        project_root / "data" / "vector_index",
        project_root / "data" / "inbox" / "elibrary",
        project_root / "data" / "inbox" / "manual_pdf",
        project_root / "reports",
        project_root / "logs",
    ]
    out["directories"] = {str(p): p.exists() for p in required_dirs}
    for p in required_dirs:
        if not p.exists():
            out["warnings"].append(f"Папка отсутствует: {p}")

    # Диск
    free = disk_free_bytes(project_root)
    out["disk_free"] = human_size(free)
    if free < 2 * 1024**3:
        out["warnings"].append("Свободного места < 2 GB. Запустите `cache cleanup`.")

    # Кэш
    cache_dir = project_root / "data" / "cache"
    out["cache"] = {
        "size": human_size(directory_size_bytes(cache_dir)),
        "limit": f"{settings.storage.max_cache_gb} GB",
    }

    # БД
    sqlite_path = settings.sqlite_path()
    out["database"] = {"path": str(sqlite_path), "exists": sqlite_path.exists()}
    if sqlite_path.exists():
        try:
            db = Database(sqlite_path)
            db.connect()
            out["database"]["schema_version"] = db.schema_version()
            out["database"]["papers"] = PaperRepository(db).count()
            out["database"]["chunks"] = ChunkRepository(db).count()
            out["database"]["reports"] = ReportRepository(db).count()
            out["database"]["recent_errors"] = SourceEventRepository(db).recent_errors(limit=5)
            out["database"]["last_job"] = JobRepository(db).latest()
            db.close()
        except Exception as exc:  # noqa: BLE001
            out["errors"].append(f"Ошибка чтения БД: {exc}")
            out["ok"] = False
    else:
        out["warnings"].append("База ещё не инициализирована. Запустите `init`.")

    # Vector index
    vec_dir = settings.vector_index_dir()
    out["vector_index"] = {
        "path": str(vec_dir),
        "tfidf_index_exists": (vec_dir / "tfidf.pkl").exists(),
        "vector_store_exists": (vec_dir / "vector_store.npz").exists(),
    }

    # Optional deps
    out["optional_dependencies"] = _check_optional()
    out["search_backend"] = (
        "sentence-transformers + simple_vector_store"
        if out["optional_dependencies"].get("sentence_transformers")
        else "tfidf (fallback)"
    )

    # NCBI config
    out["pubmed"] = {
        "email_set": bool(settings.pubmed.email),
        "api_key_set": bool(settings.pubmed.api_key),
        "rate_limit_rps": (
            settings.pubmed.max_requests_per_second_with_key
            if settings.pubmed.api_key
            else min(settings.pubmed.max_requests_per_second_without_key, 2.0)
        ),
    }
    if not settings.pubmed.email:
        out["warnings"].append("NCBI_EMAIL не задан. PubMed просит email в каждом запросе.")

    out["pubmed"]["dns_reachable"] = _check_pubmed_dns()
    if not out["pubmed"]["dns_reachable"]:
        out["warnings"].append("Нет связи с eutils.ncbi.nlm.nih.gov (это нормально без интернета).")

    # uv / launchctl
    out["tooling"] = {
        "uv": shutil.which("uv") is not None,
        "launchctl": shutil.which("launchctl") is not None,
        "ruff": shutil.which("ruff") is not None,
        "pytest": shutil.which("pytest") is not None,
    }

    return out
