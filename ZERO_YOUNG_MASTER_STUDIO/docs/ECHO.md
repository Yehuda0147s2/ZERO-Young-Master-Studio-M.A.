# ECHO Communication Protocol

ECHO routes all inter-agent communication through persistent SQLite storage (`messages` table) so agents never directly mutate each other's internal state.

## Message Schema
```json
{
  "message_id": "MSG-A1B2C3D4E5",
  "sender": "NOVA",
  "receiver": "PIXEL",
  "project_id": "PRJ-1234ABCD",
  "message_type": "task_handoff",
  "content": "Research and source references completed.",
  "attachments": ["projects/PRJ-1234ABCD/outputs/01_research_brief.md"],
  "timestamp": "2026-12-10T00:00:00+00:00",
  "status": "delivered"
}
```

## Phase 3 Collaboration Message Types
- `agent_request` (`EchoMessageBus.send_request`): Structured query or review request sent from an orchestrator or peer agent.
- `agent_response` (`EchoMessageBus.send_response`): Role-specific response returned back to the requester.
- `task_delegation` (`EchoMessageBus.delegate_task`): Tracked task assignment dispatched prior to execution.
- `collaboration_sessions` table records multi-agent workflow status and summaries executed via `zero agents collaborate <PROJECT_ID>`.

## Guarantees
- **Idempotency:** Duplicate `idempotency_key` submissions return the original persisted message instead of double-delivering.
- **Retries:** Delivery errors increment `retry_count` and transition to `failed` only after `max_retries`.
- **Auditability:** Every message is queryable via `zero echo history` and logged in `system_logs`.
