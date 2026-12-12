"""In-process asynchronous and synchronous event bus for internal lifecycle events."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable


@dataclass(frozen=True)
class Event:
    topic: str
    payload: dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class EventBus:
    """Lightweight pub/sub event bus decoupled from persistence."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[Callable[[Event], Any]]] = defaultdict(list)

    def subscribe(self, topic: str, handler: Callable[[Event], Any]) -> None:
        self._handlers[topic].append(handler)

    def publish(self, topic: str, payload: dict[str, Any]) -> Event:
        event = Event(topic=topic, payload=payload)
        for handler in list(self._handlers.get(topic, ())) + list(self._handlers.get("*", ())):
            result = handler(event)
            if asyncio.iscoroutine(result):
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(result)
                except RuntimeError:
                    asyncio.run(result)
        return event
