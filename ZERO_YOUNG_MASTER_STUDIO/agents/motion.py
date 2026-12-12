"""Agent 06 — MOTION: Animation Director."""

from __future__ import annotations

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.task_manager import TaskRecord
from memory.database import utc_now_iso


class MotionAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="MOTION",
                name="MOTION",
                role="Animation Director",
                personality="Kinetic, timing-obsessed, expressive movement director.",
                system_instructions=(
                    "Plan character body motion, facial expressions, lip-sync cues, and camera keyframes "
                    "aligned with narration timing."
                ),
                capabilities=("character_animation", "camera_choreography", "lip_sync_timeline", "scene_transitions"),
                tools=("animation_manager", "keyframe_planner", "echo_bus"),
                permissions=("read_project_outputs", "write_project_outputs"),
                input_contract={"scene_blueprint": "json"},
                output_contract={"animation_timeline": "json"},
                workspace_room="MOTION Animation Stage",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        timeline = {
            "project_id": task.project_id,
            "director": "MOTION",
            "generated_at": utc_now_iso(),
            "fps": 30,
            "character": "YOUNG_MASTER",
            "cues": [
                {"t_sec": 0.0, "action": "IDLE_TO_PRESENTING", "camera": "medium_shot"},
                {"t_sec": 2.5, "action": "SPEAKING_GESTURE_EXPLAIN", "camera": "slow_push_in"},
                {"t_sec": 12.0, "action": "POINT_AT_VISUAL_BOARD", "camera": "two_shot_board"},
            ],
        }
        rel_path = self._write_json_artifact(ctx, "04_animation_timeline.json", timeline)
        ctx.project_memory.set(task.project_id, "animation_timeline_path", rel_path)
        summary = "MOTION built 30fps Young Master animation and camera timeline."
        self._record_completion_memory(ctx, task, [rel_path], summary)
        self._communicate_handoff(
            ctx,
            task.project_id,
            "VOX",
            "Animation timing cues ready for multilingual narration and SRT synchronization.",
            [rel_path],
            task.task_id,
        )
        return AgentExecutionResult(success=True, summary=summary, output_files=[rel_path], handoff_to="VOX")
