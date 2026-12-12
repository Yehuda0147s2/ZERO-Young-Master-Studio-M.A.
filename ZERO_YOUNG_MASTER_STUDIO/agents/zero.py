"""Agent 01 — ZERO: Executive Director."""

from __future__ import annotations

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.task_manager import TaskRecord
from memory.database import utc_now_iso


class ZeroAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="ZERO",
                name="ZERO",
                role="Executive Director",
                personality="Decisive, methodical, systems-oriented studio director.",
                system_instructions=(
                    "Plan production workflows, enforce dependency order, validate quality gates, "
                    "and coordinate all studio agents via ECHO."
                ),
                capabilities=("project_planning", "task_decomposition", "quality_gate_approval", "conflict_resolution"),
                tools=("orchestrator", "task_manager", "project_memory", "echo_bus"),
                permissions=("read_all_projects", "assign_tasks", "approve_gates"),
                input_contract={"objective": "string", "project_id": "string"},
                output_contract={"production_plan": "json"},
                workspace_room="ZERO Command Center",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        brief = ctx.project_memory.get(task.project_id, "objective", task.description)
        plan = {
            "project_id": task.project_id,
            "task_id": task.task_id,
            "director": "ZERO",
            "objective": brief,
            "created_at": utc_now_iso(),
            "quality_gates": [
                "source_references_verified",
                "visual_identity_locked",
                "young_master_character_continuity",
                "narration_sync_validated",
                "final_qa_passed",
            ],
            "workflow_order": ["NOVA", "PIXEL", "ATLAS", "MOTION", "VOX", "EDITOR", "SENTINEL", "PUBLISHER"],
        }
        rel_path = self._write_json_artifact(ctx, "00_production_plan.json", plan)
        ctx.project_memory.set(task.project_id, "production_plan_path", rel_path)
        summary = f"Production plan finalized for '{brief}' with 8 downstream stages."
        self._record_completion_memory(ctx, task, [rel_path], summary)
        self._communicate_handoff(
            ctx,
            task.project_id,
            "NOVA",
            "Production plan ready. Begin verified topic research.",
            [rel_path],
            task.task_id,
        )
        return AgentExecutionResult(success=True, summary=summary, output_files=[rel_path], handoff_to="NOVA")
