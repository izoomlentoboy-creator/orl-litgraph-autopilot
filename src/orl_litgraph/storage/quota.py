"""Контроль размера кэша и удаление старых файлов."""

from __future__ import annotations

import logging
from pathlib import Path

from orl_litgraph.utils.files import directory_size_bytes, human_size

log = logging.getLogger(__name__)


def cache_status(cache_dir: Path, max_gb: float) -> dict:
    size = directory_size_bytes(cache_dir)
    limit = int(max_gb * 1024**3)
    return {
        "path": str(cache_dir),
        "size_bytes": size,
        "size_human": human_size(size),
        "limit_bytes": limit,
        "limit_human": human_size(limit),
        "over_limit": size > limit,
    }


def cleanup_cache(cache_dir: Path, max_gb: float, max_pdf_gb: float) -> dict:
    """Удаляет самые старые файлы, пока не уложимся в лимит."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    deleted: list[str] = []

    files = sorted(
        (f for f in cache_dir.rglob("*") if f.is_file()),
        key=lambda f: f.stat().st_mtime,
    )

    pdf_limit = int(max_pdf_gb * 1024**3)
    pdf_total = sum(f.stat().st_size for f in files if f.suffix.lower() == ".pdf")
    if pdf_total > pdf_limit:
        for f in [f for f in files if f.suffix.lower() == ".pdf"]:
            if pdf_total <= pdf_limit:
                break
            try:
                size = f.stat().st_size
                f.unlink()
                deleted.append(str(f))
                pdf_total -= size
            except OSError as e:
                log.warning("Не удалось удалить %s: %s", f, e)

    cache_limit = int(max_gb * 1024**3)
    total = directory_size_bytes(cache_dir)
    if total > cache_limit:
        files = sorted(
            (f for f in cache_dir.rglob("*") if f.is_file()),
            key=lambda f: f.stat().st_mtime,
        )
        for f in files:
            if total <= cache_limit:
                break
            try:
                size = f.stat().st_size
                f.unlink()
                deleted.append(str(f))
                total -= size
            except OSError as e:
                log.warning("Не удалось удалить %s: %s", f, e)

    return {
        "deleted_count": len(deleted),
        "deleted_files": deleted[:20],
        "size_after_human": human_size(directory_size_bytes(cache_dir)),
    }
