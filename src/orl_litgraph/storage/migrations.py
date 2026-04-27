"""Минимальная система миграций. Сейчас единственная схема — v1."""

from __future__ import annotations

from orl_litgraph.storage.database import Database

CURRENT_VERSION = "1"


def ensure_schema(db: Database) -> str:
    db.init_schema()
    version = db.schema_version()
    if version is None:
        db.execute(
            "INSERT OR IGNORE INTO schema_meta(key, value) VALUES ('version', ?)",
            (CURRENT_VERSION,),
        )
        version = CURRENT_VERSION
    return version
