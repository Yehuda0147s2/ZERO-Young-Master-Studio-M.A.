"""`zero echo ...` commands."""

from __future__ import annotations

import json

from communication.message_models import MessageType
from core.config import load_config
from core.orchestrator import ZeroOrchestrator


def run_echo_status(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    status = orchestrator.echo.get_status()
    if as_json:
        print(json.dumps(status, indent=2))
    else:
        print(f"ECHO Status: {status['status']}")
        print(
            f"  Messages: total={status['total_messages']} queued={status['queued']} "
            f"delivered={status['delivered']} acknowledged={status['acknowledged']} failed={status['failed']}"
        )
        print(f"  Subscribers: {', '.join(status['registered_subscribers'])}")
    return 0


def run_echo_history(
    project_id: str | None = None,
    agent_id: str | None = None,
    limit: int = 25,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    messages = orchestrator.echo.history.list_messages(
        project_id=project_id, agent_id=agent_id, limit=limit
    )
    if as_json:
        print(json.dumps({"messages": [m.to_dict() for m in messages]}, indent=2))
    else:
        if not messages:
            print("No ECHO messages recorded yet.")
        for m in messages:
            proj = m.project_id or "-"
            mtype = m.message_type.value if isinstance(m.message_type, MessageType) else str(m.message_type)
            mstatus = m.status.value if hasattr(m.status, "value") else str(m.status)
            print(
                f"  {m.timestamp} | {m.message_id} | {m.sender} -> {m.receiver} "
                f"[{mtype}] ({mstatus}) project={proj} | {m.content}"
            )
    return 0


def run_echo_send(
    sender: str,
    receiver: str,
    content: str,
    project_id: str | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    # Validate participants exist (or ALL for broadcast)
    orchestrator.agents.get(sender)
    if receiver.upper() != "ALL":
        orchestrator.agents.get(receiver)
    msg = orchestrator.echo.send(
        sender=sender.upper(),
        receiver=receiver.upper(),
        content=content,
        message_type=MessageType.BROADCAST if receiver.upper() == "ALL" else MessageType.AGENT_MESSAGE,
        project_id=project_id,
    )
    if as_json:
        print(json.dumps(msg.to_dict(), indent=2))
    else:
        print(f"Sent {msg.message_id}: {msg.sender} -> {msg.receiver} ({msg.status.value if hasattr(msg.status, 'value') else msg.status})")
    return 0
