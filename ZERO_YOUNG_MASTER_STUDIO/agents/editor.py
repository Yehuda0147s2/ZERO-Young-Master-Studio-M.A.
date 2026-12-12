"""Agent 08 — EDITOR: Video Production Specialist."""

from __future__ import annotations

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.permissions import resolve_confined_path
from core.task_manager import TaskRecord
from factory.media_pipeline import assemble_studio_video
from memory.database import utc_now_iso


class EditorAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="EDITOR",
                name="EDITOR",
                role="Video Production Specialist",
                personality="Disciplined, frame-accurate assembly specialist.",
                system_instructions=(
                    "Assemble edit decision lists, aspect ratio profiles (16:9, 9:16, 1:1), "
                    "and FFmpeg render manifests from verified upstream deliverables."
                ),
                capabilities=("timeline_assembly", "aspect_ratio_packaging", "subtitle_burn_spec", "render_manifest"),
                tools=("edl_builder", "ffmpeg_adapter", "echo_bus"),
                permissions=("read_project_outputs", "write_project_outputs"),
                input_contract={"animation_timeline": "json", "subtitles_srt": "srt"},
                output_contract={"edit_manifest": "json", "video_preview": "mp4"},
                workspace_room="EDITOR Production Room",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        title = str(ctx.project_memory.get(task.project_id, "title", task.project_id))
        objective = str(ctx.project_memory.get(task.project_id, "objective", task.description))

        audio_rel = ctx.project_memory.get(task.project_id, "narration_audio_path")
        srt_rel = ctx.project_memory.get(task.project_id, "subtitles_srt_path")
        audio_path = resolve_confined_path(ctx.root_dir, audio_rel) if isinstance(audio_rel, str) and audio_rel else None
        srt_path = resolve_confined_path(ctx.root_dir, srt_rel) if isinstance(srt_rel, str) and srt_rel else None

        outputs_dir = resolve_confined_path(ctx.project_dir, "outputs")
        mp4_target = resolve_confined_path(outputs_dir, "06_studio_preview.mp4")
        render_info = assemble_studio_video(
            output_mp4_path=mp4_target,
            audio_wav_path=audio_path,
            subtitles_srt_path=srt_path,
            title=title,
            objective=objective,
            cwd=ctx.root_dir,
            duration_seconds=6,
        )

        video_rel_path: str | None = None
        output_files: list[str] = []
        if render_info.get("rendered"):
            video_rel_path = str(mp4_target.relative_to(ctx.root_dir))
            ctx.project_memory.set(task.project_id, "video_output_path", video_rel_path)

        manifest = {
            "project_id": task.project_id,
            "editor": "EDITOR",
            "assembled_at": utc_now_iso(),
            "aspect_ratios": ["16:9", "9:16", "1:1"],
            "sources": {
                "visual_identity": ctx.project_memory.get(task.project_id, "visual_identity_path"),
                "scene_blueprint": ctx.project_memory.get(task.project_id, "scene_blueprint_path"),
                "scene_gltf": ctx.project_memory.get(task.project_id, "scene_gltf_path"),
                "animation_timeline": ctx.project_memory.get(task.project_id, "animation_timeline_path"),
                "narration_script": ctx.project_memory.get(task.project_id, "narration_script_path"),
                "narration_audio": audio_rel,
                "subtitles_srt": srt_rel,
            },
            "video_output_path": video_rel_path,
            "render_result": render_info,
            "render_phase_status": "rendered_mp4_ready" if render_info.get("rendered") else "manifest_ready_no_ffmpeg",
        }
        rel_path = self._write_json_artifact(ctx, "06_edit_manifest.json", manifest)
        ctx.project_memory.set(task.project_id, "edit_manifest_path", rel_path)
        output_files.append(rel_path)
        if video_rel_path:
            output_files.append(video_rel_path)

        summary = (
            f"EDITOR rendered 1280x720 MP4 preview and edit manifest ({manifest['render_phase_status']})."
            if video_rel_path
            else "EDITOR assembled multi-aspect edit manifest (FFmpeg unavailable for MP4 render)."
        )
        self._record_completion_memory(ctx, task, output_files, summary)
        self._communicate_handoff(
            ctx,
            task.project_id,
            "SENTINEL",
            "Edit manifest and media render assembled. Run quality inspection and integrity verification.",
            output_files,
            task.task_id,
        )
        return AgentExecutionResult(success=True, summary=summary, output_files=output_files, handoff_to="SENTINEL")
