"""Structured message schemas for the ECHO communication engine."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from memory.database import utc_now_iso


class MessageType(str, Enum):
    AGENT_MESSAGE = "agent_message"
    AGENT_REQUEST = "agent_request"
    AGENT_RESPONSE = "agent_response"
    TASK_DELEGATION = "task_delegation"
    BROADCAST = "broadcast"
    PRIVATE = "private"
    TASK_HANDOFF = "task_handoff"
    FAILURE_NOTIFICATION = "failure_notification"
    WORK_SUMMARY = "work_summary"
    CONTEXT_SYNC = "context_sync"


class MessageStatus(str, Enum):
    QUEUED = "queued"
    DELIVERED = "delivered"
    ACKNOWLEDGED = "acknowledged"
    FAILED = "failed"


@dataclass
class EchoMessage:
    """Canonical structured message exchanged via ECHO."""

    sender: str
    receiver: str
    message_type: MessageType | str
    content: str
    project_id: str | None = None
    attachments: list[str] = field(default_factory=list)
    priority: int = 5
    message_id: str = field(default_factory=lambda: f"MSG-{uuid.uuid4().hex[:10].upper()}")
    timestamp: str = field(default_factory=utc_now_iso)
    status: MessageStatus | str = MessageStatus.QUEUED
    retry_count: int = 0
    idempotency_key: str | None = None
    error_info: str | None = None
    correlation_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "message_id": self.message_id,
            "sender": self.sender,
            "receiver": self.receiver,
            "project_id": self.project_id,
            "message_type": self.message_type.value
            if isinstance(self.message_type, MessageType)
            else str(self.message_type),
            "content": self.content,
            "attachments": list(self.attachments),
            "timestamp": self.timestamp,
            "status": self.status.value
            if isinstance(self.status, MessageStatus)
            else str(self.status),
            "priority": self.priority,
            "retry_count": self.retry_count,
            "idempotency_key": self.idempotency_key,
            "error_info": self.error_info,
            "correlation_id": self.correlation_id,
        }
