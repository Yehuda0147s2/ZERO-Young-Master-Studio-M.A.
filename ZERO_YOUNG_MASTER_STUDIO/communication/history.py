"""Persistent query interface for ECHO communication history."""

from __future__ import annotations

from typing import Any

from communication.message_models import EchoMessage, MessageStatus, MessageType
from memory.database import Database


class MessageHistory:
    """Queries ECHO messages filtered by project, participant, or type."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def list_messages(
        self,
        project_id: str | None = None,
        agent_id: str | None = None,
        limit: int = 50,
    ) -> list[EchoMessage]:
        clauses: list[str] = []
        params: list[Any] = []
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        if agent_id:
            clauses.append("(sender = ? OR receiver = ? OR receiver = 'ALL')")
            params.extend([agent_id, agent_id])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        safe_limit = max(1, min(500, limit))
        params.append(safe_limit)

        with self.db.connect() as conn:
            meta_tbl = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='echo_message_meta'"
            ).fetchone()
            if meta_tbl is not None:
                rows = conn.execute(
                    f"""
                    SELECT m.*, em.correlation_id
                    FROM messages m
                    LEFT JOIN echo_message_meta em ON em.message_id = m.message_id
                    {where_sql.replace('project_id', 'm.project_id').replace('sender', 'm.sender').replace('receiver', 'm.receiver')}
                    ORDER BY m.timestamp DESC
                    LIMIT ?
                    """,
                    params,
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT *, NULL AS correlation_id FROM messages {where_sql} ORDER BY timestamp DESC LIMIT ?",
                    params,
                ).fetchall()

        return [
            EchoMessage(
                message_id=r["message_id"],
                sender=r["sender"],
                receiver=r["receiver"],
                project_id=r["project_id"],
                message_type=MessageType(r["message_type"]),
                content=r["content"],
                attachments=self.db.loads(r["attachments_json"], []),
                timestamp=r["timestamp"],
                status=MessageStatus(r["status"]),
                priority=int(r["priority"]),
                retry_count=int(r["retry_count"]),
                idempotency_key=r["idempotency_key"],
                error_info=r["error_info"],
                correlation_id=r["correlation_id"],
            )
            for r in rows
        ]
