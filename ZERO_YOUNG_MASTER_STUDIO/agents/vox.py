"""Agent 07 — VOX: Voice and Audio Director."""

from __future__ import annotations

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.permissions import resolve_confined_path
from core.task_manager import TaskRecord
from factory.media_pipeline import generate_studio_wav
from memory.database import utc_now_iso


class VoxAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="VOX",
                name="VOX",
                role="Voice and Audio Director",
                personality="Articulate, rhythm-conscious multilingual audio director.",
                system_instructions=(
                    "Prepare narration scripts, multilingual cues including Hebrew RTL subtitles, "
                    "and local TTS configuration manifests."
                ),
                capabilities=("script_narration", "multilingual_rtl_subtitles", "tts_manifest", "audio_sync"),
                tools=("srt_formatter", "tts_registry", "echo_bus"),
                permissions=("read_project_outputs", "write_project_outputs"),
                input_contract={"research_brief": "markdown", "animation_timeline": "json"},
                output_contract={"narration_script": "markdown", "subtitles_srt": "srt", "narration_audio": "wav"},
                workspace_room="VOX Audio Studio",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        objective = str(ctx.project_memory.get(task.project_id, "objective", task.description))
        script_md = (
            f"# Narration Script — {objective}\n\n"
            f"- **Director:** VOX\n"
            f"- **Generated At:** `{utc_now_iso()}`\n"
            "- **Languages Prepared:** English (`en`), Hebrew RTL (`he`)\n\n"
            "## Cue 1 (00:00 - 00:03)\n"
            f"**EN:** Welcome to Young Master Studio. Today we explore {objective}.\n\n"
            "## Cue 2 (00:03 - 00:06)\n"
            f"**HE (RTL):** ברוכים הבאים לסטודיו יאנג מאסטר. היום נלמד על {objective}.\n"
        )
        srt_text = (
            "1\n"
            "00:00:00,000 --> 00:00:03,000\n"
            f"Welcome to Young Master Studio: {objective}\n\n"
            "2\n"
            "00:00:03,000 --> 00:00:06,000\n"
            f"\u202bברוכים הבאים לסטודיו יאנג מאסטר: {objective}\u202c\n"
        )
        script_path = self._write_project_artifact(ctx, "05_narration_script.md", script_md)
        srt_path = self._write_project_artifact(ctx, "05_subtitles.srt", srt_text)

        outputs_dir = resolve_confined_path(ctx.project_dir, "outputs")
        wav_target = resolve_confined_path(outputs_dir, "05_narration_cue.wav")
        generate_studio_wav(wav_target, duration_seconds=6.0, sample_rate=22050, seed_text=objective)
        wav_path = str(wav_target.relative_to(ctx.root_dir))

        ctx.project_memory.set(task.project_id, "narration_script_path", script_path)
        ctx.project_memory.set(task.project_id, "subtitles_srt_path", srt_path)
        ctx.project_memory.set(task.project_id, "narration_audio_path", wav_path)

        summary = "VOX authored multilingual script, Hebrew RTL SRT subtitles, and synthesized PCM WAV audio bed."
        self._record_completion_memory(ctx, task, [script_path, srt_path, wav_path], summary)
        self._communicate_handoff(
            ctx,
            task.project_id,
            "EDITOR",
            "Narration script, RTL subtitles, and WAV audio track prepared for video assembly.",
            [script_path, srt_path, wav_path],
            task.task_id,
        )
        return AgentExecutionResult(
            success=True,
            summary=summary,
            output_files=[script_path, srt_path, wav_path],
            handoff_to="EDITOR",
        )
