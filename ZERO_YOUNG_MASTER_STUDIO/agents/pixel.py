"""Agent 05 — PIXEL: Visual Designer."""

from __future__ import annotations

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.task_manager import TaskRecord
from memory.database import utc_now_iso


class PixelAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="PIXEL",
                name="PIXEL",
                role="Visual Designer",
                personality="Deliberate, contrast-driven, detail-focused art director.",
                system_instructions=(
                    "Define visual identity, typography, color tokens, thumbnail layout, and character wardrobe continuity."
                ),
                capabilities=("visual_identity", "thumbnail_spec", "wardrobe_continuity", "graphics_prep"),
                tools=("palette_validator", "svg_composer", "echo_bus"),
                permissions=("read_project_outputs", "write_project_outputs"),
                input_contract={"research_brief": "markdown"},
                output_contract={"visual_spec": "json", "thumbnail_cover": "svg"},
                workspace_room="PIXEL Creative Studio",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        objective = str(ctx.project_memory.get(task.project_id, "objective", task.description))
        spec_payload = {
            "project_id": task.project_id,
            "designer": "PIXEL",
            "generated_at": utc_now_iso(),
            "palette": {"canvas": "#0F172A", "surface": "#1E293B", "accent": "#D4A017", "ink": "#F8FAFC"},
            "young_master_wardrobe_lock": {
                "jacket": "royal blue and gold trim",
                "shirt": "matte black",
                "trousers": "dark charcoal",
                "footwear": "clean sneakers",
                "eyewear": "dark-framed glasses",
            },
        }
        spec_path = self._write_json_artifact(ctx, "02_visual_identity.json", spec_payload)
        safe_title = objective.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")[:64]
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720">\n'
            '  <rect width="1280" height="720" fill="#0F172A"/>\n'
            '  <rect x="64" y="64" width="1152" height="592" fill="#1E293B" stroke="#D4A017" stroke-width="3"/>\n'
            f'  <text x="110" y="340" fill="#F8FAFC" font-family="sans-serif" font-size="48" font-weight="700">{safe_title}</text>\n'
            '  <text x="110" y="405" fill="#D4A017" font-family="sans-serif" font-size="24">ZERO — YOUNG MASTER STUDIO</text>\n'
            '</svg>\n'
        )
        svg_path = self._write_project_artifact(ctx, "02_thumbnail_draft.svg", svg)
        ctx.project_memory.set(task.project_id, "visual_identity_path", spec_path)

        summary = f"PIXEL locked visual identity and SVG thumbnail draft for '{objective}'."
        self._record_completion_memory(ctx, task, [spec_path, svg_path], summary)
        self._communicate_handoff(
            ctx,
            task.project_id,
            "ATLAS",
            "Visual identity and wardrobe lock prepared; ready for 3D scene assembly.",
            [spec_path, svg_path],
            task.task_id,
        )
        return AgentExecutionResult(
            success=True,
            summary=summary,
            output_files=[spec_path, svg_path],
            handoff_to="ATLAS",
        )
