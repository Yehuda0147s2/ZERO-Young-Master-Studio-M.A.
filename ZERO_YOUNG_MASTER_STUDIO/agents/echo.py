"""Agent 02 — ECHO: Communication Director."""

from __future__ import annotations

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.task_manager import TaskRecord
from memory.database import utc_now_iso


class EchoAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="ECHO",
                name="ECHO",
                role="Communication Director",
                personality="Precise, reliable, event-driven routing coordinator.",
                system_instructions=(
                    "Maintain message queues, verify handoffs, deduplicate deliveries, and log communication audits."
                ),
                capabilities=("message_routing", "queue_management", "handoff_verification", "audit_reporting"),
                tools=("echo_bus", "message_queue", "message_history"),
                permissions=("route_messages", "read_message_history"),
                input_contract={"project_id": "string"},
                output_contract={"communication_audit": "json"},
                workspace_room="ECHO Communication Center",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        messages = ctx.echo.history.list_messages(project_id=task.project_id, limit=100)
        report = {
            "project_id": task.project_id,
            "audited_at": utc_now_iso(),
            "bus_status": ctx.echo.get_status(),
            "project_message_count": len(messages),
            "messages": [m.to_dict() for m in messages],
        }
        rel_path = self._write_json_artifact(ctx, "echo_communication_audit.json", report)
        summary = f"ECHO audited {len(messages)} persistent messages for project {task.project_id}."
        self._record_completion_memory(ctx, task, [rel_path], summary)
        return AgentExecutionResult(success=True, summary=summary, output_files=[rel_path])
