"""SQLite-обёртка с поддержкой WAL и FK."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = None
        self._lock = Lock()

    def connect(self) -> sqlite3.Connection:
        if self._conn is None:
            conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            self._conn = conn
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def init_schema(self, schema_path: Path | None = None) -> None:
        path = schema_path or SCHEMA_PATH
        sql = path.read_text(encoding="utf-8")
        conn = self.connect()
        with self._lock:
            conn.executescript(sql)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect()
        with self._lock:
            try:
                conn.execute("BEGIN")
                yield conn
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

    def execute(self, sql: str, params: tuple | dict | None = None) -> sqlite3.Cursor:
        conn = self.connect()
        with self._lock:
            return conn.execute(sql, params or ())

    def executemany(self, sql: str, seq_params: list) -> sqlite3.Cursor:
        conn = self.connect()
        with self._lock:
            return conn.executemany(sql, seq_params)

    def fetchone(self, sql: str, params: tuple | dict | None = None) -> sqlite3.Row | None:
        return self.execute(sql, params).fetchone()

    def fetchall(self, sql: str, params: tuple | dict | None = None) -> list[sqlite3.Row]:
        return self.execute(sql, params).fetchall()

    def schema_version(self) -> str | None:
        try:
            row = self.fetchone("SELECT value FROM schema_meta WHERE key='version'")
        except sqlite3.OperationalError:
            return None
        return row["value"] if row else None

    def vacuum(self) -> None:
        conn = self.connect()
        with self._lock:
            conn.execute("VACUUM")


_DB_CACHE: dict[str, Database] = {}


def get_database(path: str | Path) -> Database:
    key = str(Path(path).resolve())
    db = _DB_CACHE.get(key)
    if db is None:
        db = Database(key)
        _DB_CACHE[key] = db
    return db
