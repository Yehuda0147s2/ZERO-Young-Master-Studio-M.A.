"""ECHO Message Bus — asynchronous & synchronous agent communication router."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Awaitable, Callable

from communication.history import MessageHistory
from communication.message_models import EchoMessage, MessageStatus, MessageType
from communication.message_queue import MessageQueue
from core.event_bus import EventBus
from core.permissions import sanitize_text_input
from memory.database import Database

MessageHandler = Callable[[EchoMessage], Awaitable[None] | None]


class EchoMessageBus:
    """Coordinates structured agent-to-agent, broadcast, and handoff messages."""

    def __init__(self, db: Database, event_bus: EventBus | None = None) -> None:
        self.db = db
        self.queue = MessageQueue(db)
        self.history = MessageHistory(db)
        self.event_bus = event_bus or EventBus()
        self._subscribers: dict[str, list[MessageHandler]] = defaultdict(list)

    def subscribe(self, agent_id: str, handler: MessageHandler) -> None:
        self._subscribers[agent_id].append(handler)

    def send(
        self,
        sender: str,
        receiver: str,
        content: str,
        message_type: MessageType = MessageType.AGENT_MESSAGE,
        project_id: str | None = None,
        attachments: list[str] | None = None,
        priority: int = 5,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
        auto_deliver: bool = True,
    ) -> EchoMessage:
        """Enqueue and optionally deliver a structured ECHO message."""
        clean_content = sanitize_text_input(content, max_length=4000)
        msg = EchoMessage(
            sender=sender,
            receiver=receiver,
            project_id=project_id,
            message_type=message_type,
            content=clean_content,
            attachments=list(attachments or []),
            priority=priority,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
        )
        stored, is_new = self.queue.enqueue(msg)
        if not is_new:
            return stored

        self.db.record_log(
            level="INFO",
            component="ECHO",
            project_id=project_id,
            message=f"{sender} -> {receiver} [{stored.message_type.value if isinstance(stored.message_type, MessageType) else stored.message_type}] {stored.message_id}",
        )
        self.event_bus.publish("echo.message.queued", stored.to_dict())

        if auto_deliver:
            self.deliver_message(stored)
            # Re-fetch updated status
            delivered = [m for m in self.history.list_messages(project_id=project_id, limit=20) if m.message_id == stored.message_id]
            if delivered:
                return delivered[0]
        return stored

    def handoff(
        self,
        sender: str,
        receiver: str,
        project_id: str,
        content: str,
        attachments: list[str] | None = None,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
    ) -> EchoMessage:
        """Send a high-priority task handoff between two agents."""
        return self.send(
            sender=sender,
            receiver=receiver,
            content=content,
            message_type=MessageType.TASK_HANDOFF,
            project_id=project_id,
            attachments=attachments,
            priority=2,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
        )

    def broadcast(
        self,
        sender: str,
        content: str,
        project_id: str | None = None,
        attachments: list[str] | None = None,
        correlation_id: str | None = None,
    ) -> EchoMessage:
        """Broadcast a message to all registered subscribers."""
        return self.send(
            sender=sender,
            receiver="ALL",
            content=content,
            message_type=MessageType.BROADCAST,
            project_id=project_id,
            attachments=attachments,
            priority=4,
            correlation_id=correlation_id,
        )

    def notify_failure(
        self,
        sender: str,
        project_id: str | None,
        error_summary: str,
        receiver: str = "ZERO",
        correlation_id: str | None = None,
    ) -> EchoMessage:
        return self.send(
            sender=sender,
            receiver=receiver,
            content=error_summary,
            message_type=MessageType.FAILURE_NOTIFICATION,
            project_id=project_id,
            priority=1,
            correlation_id=correlation_id,
        )

    def notify_provider_failure(
        self,
        sender: str,
        project_id: str | None,
        provider_name: str,
        failure_category: str,
        error_summary: str,
        correlation_id: str | None = None,
    ) -> EchoMessage:
        return self.notify_failure(
            sender=sender,
            project_id=project_id,
            error_summary=f"Provider failure [{provider_name}:{failure_category}]: {error_summary}",
            correlation_id=correlation_id,
        )

    def send_request(
        self,
        sender: str,
        receiver: str,
        project_id: str | None,
        content: str,
        attachments: list[str] | None = None,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
    ) -> EchoMessage:
        """Send a structured intelligence request from one agent to another."""
        return self.send(
            sender=sender,
            receiver=receiver,
            content=content,
            message_type=MessageType.AGENT_REQUEST,
            project_id=project_id,
            attachments=attachments,
            priority=2,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
        )

    def send_response(
        self,
        sender: str,
        receiver: str,
        project_id: str | None,
        content: str,
        attachments: list[str] | None = None,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
    ) -> EchoMessage:
        """Send a structured response back to a requesting agent."""
        return self.send(
            sender=sender,
            receiver=receiver,
            content=content,
            message_type=MessageType.AGENT_RESPONSE,
            project_id=project_id,
            attachments=attachments,
            priority=2,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
        )

    def delegate_task(
        self,
        sender: str,
        receiver: str,
        project_id: str,
        task_id: str,
        instruction: str,
        correlation_id: str | None = None,
    ) -> EchoMessage:
        """Delegate a specific tracked task via ECHO with idempotency protection."""
        return self.send(
            sender=sender,
            receiver=receiver,
            content=f"[{task_id}] {instruction}",
            message_type=MessageType.TASK_DELEGATION,
            project_id=project_id,
            priority=2,
            idempotency_key=f"delegate:{project_id}:{task_id}:{sender}->{receiver}",
            correlation_id=correlation_id,
        )

    def deliver_message(self, msg: EchoMessage) -> bool:
        """Deliver a single message to registered subscribers or mark delivered if persisted."""
        targets = (
            list(self._subscribers.keys())
            if msg.receiver == "ALL"
            else ([msg.receiver] if msg.receiver in self._subscribers else [])
        )
        try:
            for target in targets:
                for handler in self._subscribers.get(target, []):
                    res = handler(msg)
                    if asyncio.iscoroutine(res):
                        try:
                            loop = asyncio.get_running_loop()
                            loop.create_task(res)
                        except RuntimeError:
                            asyncio.run(res)
            self.queue.mark_delivered(msg.message_id)
            self.event_bus.publish("echo.message.delivered", {"message_id": msg.message_id})
            return True
        except Exception as exc:
            self.queue.mark_retry_or_failed(msg.message_id, str(exc))
            self.db.record_log(
                level="ERROR",
                component="ECHO",
                project_id=msg.project_id,
                message=f"Delivery error for {msg.message_id}: {exc}",
            )
            return False

    async def process_queue_async(self, receiver: str | None = None) -> int:
        """Asynchronously drain queued messages."""
        pending = self.queue.fetch_pending(receiver=receiver)
        delivered_count = 0
        for msg in pending:
            if self.deliver_message(msg):
                delivered_count += 1
            await asyncio.sleep(0)
        return delivered_count

    def get_status(self) -> dict[str, object]:
        counts = self.queue.get_counts_by_status()
        total = sum(counts.values())
        return {
            "engine": "ECHO",
            "status": "OPERATIONAL",
            "total_messages": total,
            "queued": counts.get(MessageStatus.QUEUED.value, 0),
            "delivered": counts.get(MessageStatus.DELIVERED.value, 0),
            "acknowledged": counts.get(MessageStatus.ACKNOWLEDGED.value, 0),
            "failed": counts.get(MessageStatus.FAILED.value, 0),
            "registered_subscribers": sorted(self._subscribers.keys()),
        }
