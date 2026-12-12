"""Persistent per-agent memory store backed by SQLite."""

from __future__ import annotations

from typing import Any

from memory.database import Database, utc_now_iso


class AgentMemoryStore:
    """Reads and writes key-value JSON memory entries scoped to an agent."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def set(self, agent_id: str, key: str, value: Any) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_memory (agent_id, memory_key, memory_value_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(agent_id, memory_key) DO UPDATE SET
                    memory_value_json = excluded.memory_value_json,
                    updated_at = excluded.updated_at
                """,
                (agent_id, key, self.db.dumps(value), utc_now_iso()),
            )

    def get(self, agent_id: str, key: str, default: Any = None) -> Any:
        with self.db.connect() as conn:
            row = conn.execute(
                """
                SELECT memory_value_json FROM agent_memory
                WHERE agent_id = ? AND memory_key = ?
                """,
                (agent_id, key),
            ).fetchone()
        if row is None:
            return default
        return self.db.loads(row["memory_value_json"], default)

    def list_all(self, agent_id: str) -> dict[str, Any]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT memory_key, memory_value_json FROM agent_memory
                WHERE agent_id = ?
                ORDER BY memory_key ASC
                """,
                (agent_id,),
            ).fetchall()
        return {row["memory_key"]: self.db.loads(row["memory_value_json"], None) for row in rows}
