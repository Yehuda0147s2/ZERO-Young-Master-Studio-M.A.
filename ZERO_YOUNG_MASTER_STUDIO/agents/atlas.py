"""Agent 04 — ATLAS: 3D World Architect."""

from __future__ import annotations

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.task_manager import TaskRecord
from memory.database import utc_now_iso
from world.studio_scene import YOUNG_MASTER_CHARACTER_SPEC, build_studio_gltf


class AtlasAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="ATLAS",
                name="ATLAS",
                role="3D World Architect",
                personality="Spatial, structural, geometry-conscious world builder.",
                system_instructions=(
                    "Design virtual headquarters rooms, scene layouts, lighting plans, and GLB/Blender asset specs "
                    "compatible with both desktop and mobile-constrained hardware."
                ),
                capabilities=("world_layout", "scene_architecture", "asset_manifesting", "blender_prep"),
                tools=("scene_manager", "asset_manager", "echo_bus"),
                permissions=("read_project_outputs", "write_project_outputs"),
                input_contract={"research_brief": "markdown", "visual_spec": "json"},
                output_contract={"scene_blueprint": "json", "studio_scene_gltf": "gltf"},
                workspace_room="ATLAS Architecture Studio",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        objective = str(ctx.project_memory.get(task.project_id, "objective", task.description))
        title = str(ctx.project_memory.get(task.project_id, "title", objective))
        with ctx.db.connect() as conn:
            agent_rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT agent_id, behavior_state, health_status, current_workload FROM agents ORDER BY agent_id"
                ).fetchall()
            ]
        gltf_doc, gltf_stats = build_studio_gltf(title=title, objective=objective, agents=agent_rows)
        gltf_path = self._write_json_artifact(ctx, "03_studio_scene.gltf", gltf_doc)

        scene = {
            "project_id": task.project_id,
            "architect": "ATLAS",
            "generated_at": utc_now_iso(),
            "environment": "ZERO_HQ_LECTURE_STAGE",
            "objective": objective,
            "render_profile": "mobile_friendly_gltf",
            "gltf_scene": gltf_path,
            "gltf_stats": gltf_stats,
            "lighting": {"key": "warm_studio_3200K", "fill": "cool_slate_5600K", "shadows": "pcf_soft"},
            "permanent_cast": [
                {
                    "character_id": YOUNG_MASTER_CHARACTER_SPEC["character_id"],
                    "age": YOUNG_MASTER_CHARACTER_SPEC["age"],
                    "appearance": "short black curly hair, glasses, goatee, blue and gold jacket, black shirt, dark trousers, sneakers",
                    "position": [0.0, 0.36, 0.0],
                }
            ],
        }
        rel_path = self._write_json_artifact(ctx, "03_scene_blueprint.json", scene)
        ctx.project_memory.set(task.project_id, "scene_blueprint_path", rel_path)
        ctx.project_memory.set(task.project_id, "scene_gltf_path", gltf_path)
        summary = f"ATLAS generated 3D scene blueprint and glTF 2.0 studio scene ({gltf_stats['nodes_count']} nodes) for '{objective}'."
        self._record_completion_memory(ctx, task, [rel_path, gltf_path], summary)
        self._communicate_handoff(
            ctx,
            task.project_id,
            "MOTION",
            "Scene blueprint and glTF 2.0 virtual stage completed with Young Master spatial coordinates.",
            [rel_path, gltf_path],
            task.task_id,
        )
        return AgentExecutionResult(success=True, summary=summary, output_files=[rel_path, gltf_path], handoff_to="MOTION")
