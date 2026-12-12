"""Agent 10 — PUBLISHER: Content Distribution Specialist."""

from __future__ import annotations

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.task_manager import TaskRecord
from memory.database import utc_now_iso


class PublisherAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="PUBLISHER",
                name="PUBLISHER",
                role="Content Distribution Specialist",
                personality="Audience-aware, policy-compliant distribution strategist.",
                system_instructions=(
                    "Prepare platform-independent distribution packages, captions, and hashtags. "
                    "Never publish publicly without explicit user authorization."
                ),
                capabilities=("package_export", "metadata_authoring", "schedule_planning", "approval_gate"),
                tools=("export_packager", "echo_bus"),
                permissions=("read_project_outputs", "write_export_packages"),
                input_contract={"qa_report": "json"},
                output_contract={"distribution_package": "json"},
                workspace_room="PUBLISHER Distribution Center",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        objective = str(ctx.project_memory.get(task.project_id, "objective", task.description))
        package = {
            "project_id": task.project_id,
            "publisher": "PUBLISHER",
            "prepared_at": utc_now_iso(),
            "public_publish_authorized": False,
            "authorization_required_note": "Explicit user authorization is mandatory before external publishing.",
            "creator_identity": "YOUNG_MASTER",
            "title": objective,
            "description": f"Educational production by ZERO — YOUNG MASTER STUDIO: {objective}",
            "hashtags": ["#YoungMasterStudio", "#OpenSourceAI", "#Education"],
            "export_formats": ["activitypub_bundle", "local_archive"],
            "qa_report": ctx.project_memory.get(task.project_id, "qa_report_path"),
        }
        rel_path = self._write_json_artifact(ctx, "08_distribution_package.json", package)
        ctx.project_memory.set(task.project_id, "distribution_package_path", rel_path)
        summary = "PUBLISHER prepared local distribution package (public publish locked pending user approval)."
        self._record_completion_memory(ctx, task, [rel_path], summary)
        return AgentExecutionResult(success=True, summary=summary, output_files=[rel_path])
