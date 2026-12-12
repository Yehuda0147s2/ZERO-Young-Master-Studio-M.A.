"""SQLite-backed ECHO message queue with idempotency and retry handling."""

from __future__ import annotations

import sqlite3
from typing import Any

from communication.message_models import EchoMessage, MessageStatus, MessageType
from memory.database import Database


class MessageQueue:
    """Persistent priority queue with duplicate-message protection and retry tracking."""

    def __init__(self, db: Database, max_retries: int = 3) -> None:
        self.db = db
        self.max_retries = max_retries

    def enqueue(self, msg: EchoMessage) -> tuple[EchoMessage, bool]:
        """Insert a message into the queue. Returns (message, is_new).

        If idempotency_key matches an existing message, returns the existing record
        without duplicating delivery.
        """
        mtype = msg.message_type.value if isinstance(msg.message_type, MessageType) else str(msg.message_type)
        mstatus = msg.status.value if isinstance(msg.status, MessageStatus) else str(msg.status)

        with self.db.connect() as conn:
            if msg.idempotency_key:
                existing = conn.execute(
                    "SELECT * FROM messages WHERE idempotency_key = ?",
                    (msg.idempotency_key,),
                ).fetchone()
                if existing is not None:
                    return self._row_to_message(existing), False

            try:
                conn.execute(
                    """
                    INSERT INTO messages (
                        message_id, sender, receiver, project_id, message_type,
                        content, attachments_json, timestamp, status, priority,
                        retry_count, idempotency_key, error_info
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        msg.message_id,
                        msg.sender,
                        msg.receiver,
                        msg.project_id,
                        mtype,
                        msg.content,
                        self.db.dumps(msg.attachments),
                        msg.timestamp,
                        mstatus,
                        max(1, min(10, int(msg.priority))),
                        msg.retry_count,
                        msg.idempotency_key,
                        msg.error_info,
                    ),
                )
                if msg.correlation_id:
                    meta_tbl = conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name='echo_message_meta'"
                    ).fetchone()
                    if meta_tbl is not None:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO echo_message_meta (
                                message_id, correlation_id, workflow_id, stage_name, created_at
                            ) VALUES (?, ?, NULL, NULL, ?)
                            """,
                            (msg.message_id, msg.correlation_id, msg.timestamp),
                        )
            except sqlite3.IntegrityError:
                existing = conn.execute(
                    "SELECT * FROM messages WHERE message_id = ?",
                    (msg.message_id,),
                ).fetchone()
                if existing is not None:
                    return self._row_to_message(existing, conn=conn), False
                raise
        return msg, True

    def fetch_pending(self, receiver: str | None = None, limit: int = 100) -> list[EchoMessage]:
        with self.db.connect() as conn:
            if receiver:
                rows = conn.execute(
                    """
                    SELECT * FROM messages
                    WHERE status = ? AND (receiver = ? OR receiver = 'ALL')
                    ORDER BY priority ASC, timestamp ASC
                    LIMIT ?
                    """,
                    (MessageStatus.QUEUED.value, receiver, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM messages
                    WHERE status = ?
                    ORDER BY priority ASC, timestamp ASC
                    LIMIT ?
                    """,
                    (MessageStatus.QUEUED.value, limit),
                ).fetchall()
            return [self._row_to_message(r, conn=conn) for r in rows]

    def mark_delivered(self, message_id: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE messages SET status = ?, error_info = NULL WHERE message_id = ?",
                (MessageStatus.DELIVERED.value, message_id),
            )

    def mark_acknowledged(self, message_id: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE messages SET status = ? WHERE message_id = ?",
                (MessageStatus.ACKNOWLEDGED.value, message_id),
            )

    def mark_retry_or_failed(self, message_id: str, error_info: str) -> MessageStatus:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT retry_count FROM messages WHERE message_id = ?",
                (message_id,),
            ).fetchone()
            if row is None:
                return MessageStatus.FAILED
            next_retry = int(row["retry_count"]) + 1
            new_status = (
                MessageStatus.FAILED if next_retry >= self.max_retries else MessageStatus.QUEUED
            )
            conn.execute(
                """
                UPDATE messages
                SET retry_count = ?, status = ?, error_info = ?
                WHERE message_id = ?
                """,
                (next_retry, new_status.value, error_info, message_id),
            )
            return new_status

    def get_counts_by_status(self) -> dict[str, int]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM messages GROUP BY status"
            ).fetchall()
        return {row["status"]: int(row["cnt"]) for row in rows}

    def _row_to_message(self, row: Any, conn: Any = None) -> EchoMessage:
        corr_id: str | None = None
        if conn is not None:
            meta_tbl = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='echo_message_meta'"
            ).fetchone()
            if meta_tbl is not None:
                meta = conn.execute(
                    "SELECT correlation_id FROM echo_message_meta WHERE message_id = ?",
                    (row["message_id"],),
                ).fetchone()
                if meta is not None:
                    corr_id = meta["correlation_id"]
        return EchoMessage(
            message_id=row["message_id"],
            sender=row["sender"],
            receiver=row["receiver"],
            project_id=row["project_id"],
            message_type=MessageType(row["message_type"]),
            content=row["content"],
            attachments=self.db.loads(row["attachments_json"], []),
            timestamp=row["timestamp"],
            status=MessageStatus(row["status"]),
            priority=int(row["priority"]),
            retry_count=int(row["retry_count"]),
            idempotency_key=row["idempotency_key"],
            error_info=row["error_info"],
            correlation_id=corr_id,
        )
