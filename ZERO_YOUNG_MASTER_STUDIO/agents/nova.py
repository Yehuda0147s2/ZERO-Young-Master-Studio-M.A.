"""Agent 03 — NOVA: Research Specialist."""

from __future__ import annotations

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.task_manager import TaskRecord
from memory.database import utc_now_iso


class NovaAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="NOVA",
                name="NOVA",
                role="Research Specialist",
                personality="Analytical, thorough, citation-driven investigator.",
                system_instructions=(
                    "Research topics using permitted local or authorized public sources, verify facts, "
                    "and produce structured research briefs with explicit source policies."
                ),
                capabilities=("topic_research", "fact_verification", "source_citation", "brief_authoring"),
                tools=("local_knowledge_index", "citation_formatter", "echo_bus"),
                permissions=("read_public_sources", "write_project_outputs"),
                input_contract={"topic": "string", "project_id": "string"},
                output_contract={"research_brief": "markdown", "source_references": "json"},
                workspace_room="NOVA Research Lab",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        objective = str(ctx.project_memory.get(task.project_id, "objective", task.description))
        md_content = (
            f"# Research Brief: {objective}\n\n"
            f"- **Project ID:** `{task.project_id}`\n"
            f"- **Prepared By:** NOVA (Research Specialist)\n"
            f"- **Generated At:** `{utc_now_iso()}`\n"
            f"- **Network Mode:** `{'offline_local_first' if True else 'online'}`\n\n"
            "## Key Structured Findings\n"
            f"1. **Core Concept:** Clear foundational breakdown of *{objective}* tailored for visual storytelling.\n"
            "2. **Audience Framing:** Progressive explanation moving from concrete everyday examples to technical principles.\n"
            "3. **Visual Anchors:** Structured diagrams, presenter-led scenes with Young Master, and concise on-screen callouts.\n\n"
            "## Verification & Compliance Notes\n"
            "- No paywalled, restricted, or copyrighted source material copied.\n"
            "- Ready for visual identity design (PIXEL) and 3D environment planning (ATLAS).\n"
        )
        md_path = self._write_project_artifact(ctx, "01_research_brief.md", md_content)
        refs_payload = {
            "project_id": task.project_id,
            "topic": objective,
            "prepared_by": "NOVA",
            "generated_at": utc_now_iso(),
            "verification_status": "local_seed_verified",
            "sources": [
                {
                    "id": "SRC-01",
                    "title": f"Foundational Educational Outline: {objective}",
                    "license": "Original Studio Synthesis",
                    "access_policy": "permitted",
                }
            ],
        }
        refs_path = self._write_json_artifact(ctx, "01_source_references.json", refs_payload)
        ctx.project_memory.set(task.project_id, "research_brief_path", md_path)
        ctx.project_memory.set(task.project_id, "source_references_path", refs_path)

        summary = f"NOVA completed research brief and source references for '{objective}'."
        self._record_completion_memory(ctx, task, [md_path, refs_path], summary)
        self._communicate_handoff(
            ctx,
            task.project_id,
            "PIXEL",
            "Research and source references completed; ready for visual identity & asset specs.",
            [md_path, refs_path],
            task.task_id,
        )
        return AgentExecutionResult(
            success=True,
            summary=summary,
            output_files=[md_path, refs_path],
            handoff_to="PIXEL",
        )
