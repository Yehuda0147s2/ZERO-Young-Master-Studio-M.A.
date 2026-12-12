"""SQLite persistence layer with parameterized queries and schema migrations."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Thread-safe SQLite database wrapper using parameterized queries."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.migrations_dir = Path(__file__).resolve().parent / "migrations"

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> list[str]:
        """Run pending SQL migrations idempotently and return newly applied version IDs."""
        applied: list[str] = []
        migration_files = sorted(self.migrations_dir.glob("*.sql"))
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL
                );
                """
            )
            existing = {
                row["version"]
                for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for migration_file in migration_files:
                version = migration_file.stem
                if version in existing:
                    continue
                sql = migration_file.read_text(encoding="utf-8")
                conn.executescript(sql)
                conn.execute(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                    (version, utc_now_iso()),
                )
                applied.append(version)
        return applied

    def is_initialized(self) -> bool:
        """Check whether core tables exist."""
        if not self.db_path.exists():
            return False
        with self.connect() as conn:
            row = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='agents'"
            ).fetchone()
            return row is not None

    def record_log(
        self,
        level: str,
        component: str,
        message: str,
        project_id: str | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO system_logs (timestamp, level, component, project_id, message)
                VALUES (?, ?, ?, ?, ?)
                """,
                (utc_now_iso(), level, component, project_id, message),
            )

    def fetch_logs(self, limit: int = 50, level: str | None = None) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 500))
        with self.connect() as conn:
            if level:
                rows = conn.execute(
                    """
                    SELECT log_id, timestamp, level, component, project_id, message
                    FROM system_logs
                    WHERE level = ?
                    ORDER BY log_id DESC
                    LIMIT ?
                    """,
                    (level.upper(), safe_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT log_id, timestamp, level, component, project_id, message
                    FROM system_logs
                    ORDER BY log_id DESC
                    LIMIT ?
                    """,
                    (safe_limit,),
                ).fetchall()
        return [dict(row) for row in rows]

    def get_counts(self) -> dict[str, int]:
        with self.connect() as conn:
            counts: dict[str, int] = {}
            for table in ("agents", "projects", "tasks", "messages", "system_logs"):
                row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {table}").fetchone()
                counts[table] = int(row["cnt"]) if row else 0
            return counts

    @staticmethod
    def dumps(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False)

    @staticmethod
    def loads(raw: str | None, default: Any) -> Any:
        if not raw:
            return default
        return json.loads(raw)
