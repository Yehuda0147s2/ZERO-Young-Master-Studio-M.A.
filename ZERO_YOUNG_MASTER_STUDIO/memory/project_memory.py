"""Persistent shared project context and memory backed by SQLite."""

from __future__ import annotations

from typing import Any

from memory.database import Database, utc_now_iso


class ProjectMemoryStore:
    """Stores shared project context, decisions, and artifact manifests."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def set(self, project_id: str, key: str, value: Any) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO project_memory (project_id, memory_key, memory_value_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(project_id, memory_key) DO UPDATE SET
                    memory_value_json = excluded.memory_value_json,
                    updated_at = excluded.updated_at
                """,
                (project_id, key, self.db.dumps(value), utc_now_iso()),
            )

    def get(self, project_id: str, key: str, default: Any = None) -> Any:
        with self.db.connect() as conn:
            row = conn.execute(
                """
                SELECT memory_value_json FROM project_memory
                WHERE project_id = ? AND memory_key = ?
                """,
                (project_id, key),
            ).fetchone()
        if row is None:
            return default
        return self.db.loads(row["memory_value_json"], default)

    def list_all(self, project_id: str) -> dict[str, Any]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT memory_key, memory_value_json FROM project_memory
                WHERE project_id = ?
                ORDER BY memory_key ASC
                """,
                (project_id,),
            ).fetchall()
        return {row["memory_key"]: self.db.loads(row["memory_value_json"], None) for row in rows}
