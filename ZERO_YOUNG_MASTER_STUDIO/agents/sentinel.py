"""Agent 09 — SENTINEL: Quality and Verification Specialist."""

from __future__ import annotations

import json

from agents.base_agent import AgentContext, AgentExecutionResult, AgentSpec, BaseAgent
from core.permissions import resolve_confined_path
from core.task_manager import TaskRecord
from memory.database import utc_now_iso


class SentinelAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            AgentSpec(
                agent_id="SENTINEL",
                name="SENTINEL",
                role="Quality and Verification Specialist",
                personality="Skeptical, thorough, zero-tolerance QA engineer.",
                system_instructions=(
                    "Inspect generated artifacts on disk, verify subtitle and manifest existence, "
                    "detect missing dependencies, and report defects before release."
                ),
                capabilities=("artifact_inspection", "subtitle_validation", "integrity_check", "defect_reporting"),
                tools=("file_inspector", "manifest_validator", "echo_bus"),
                permissions=("read_project_outputs", "write_qa_reports"),
                input_contract={"edit_manifest": "json"},
                output_contract={"qa_report": "json"},
                workspace_room="SENTINEL Quality Lab",
            )
        )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        expected_keys = [
            "production_plan_path",
            "research_brief_path",
            "source_references_path",
            "visual_identity_path",
            "scene_blueprint_path",
            "scene_gltf_path",
            "animation_timeline_path",
            "narration_script_path",
            "subtitles_srt_path",
            "narration_audio_path",
            "edit_manifest_path",
        ]
        checks: list[dict[str, object]] = []
        defects: list[str] = []
        for key in expected_keys:
            rel = ctx.project_memory.get(task.project_id, key)
            if not isinstance(rel, str) or not rel:
                defects.append(f"Missing project memory reference: {key}")
                checks.append({"key": key, "path": None, "ok": False})
                continue
            target = resolve_confined_path(ctx.root_dir, rel)
            exists = target.is_file() and target.stat().st_size > 0
            header_ok = True
            if exists and key == "scene_gltf_path":
                try:
                    doc = json.loads(target.read_text(encoding="utf-8"))
                    header_ok = doc.get("asset", {}).get("version") == "2.0" and bool(doc.get("meshes"))
                except Exception:
                    header_ok = False
                if not header_ok:
                    defects.append(f"Invalid glTF 2.0 structure in {rel}")
            elif exists and key == "narration_audio_path":
                head = target.read_bytes()[:12]
                header_ok = head.startswith(b"RIFF") and head[8:12] == b"WAVE"
                if not header_ok:
                    defects.append(f"Invalid WAV header in {rel}")

            if not exists:
                defects.append(f"Missing or empty artifact on disk: {rel}")
            checks.append(
                {
                    "key": key,
                    "path": rel,
                    "bytes": target.stat().st_size if target.is_file() else 0,
                    "ok": exists and header_ok,
                }
            )

        video_rel = ctx.project_memory.get(task.project_id, "video_output_path")
        if isinstance(video_rel, str) and video_rel:
            v_target = resolve_confined_path(ctx.root_dir, video_rel)
            v_exists = v_target.is_file() and v_target.stat().st_size > 16
            v_head = v_target.read_bytes()[:16] if v_exists else b""
            v_ok = v_exists and b"ftyp" in v_head
            if not v_ok:
                defects.append(f"Invalid or missing MP4 container header: {video_rel}")
            checks.append(
                {
                    "key": "video_output_path",
                    "path": video_rel,
                    "bytes": v_target.stat().st_size if v_target.is_file() else 0,
                    "ok": v_ok,
                }
            )

        passed = len(defects) == 0
        qa_report = {
            "project_id": task.project_id,
            "inspector": "SENTINEL",
            "inspected_at": utc_now_iso(),
            "passed": passed,
            "checks": checks,
            "defects": defects,
        }
        rel_path = self._write_json_artifact(ctx, "07_qa_report.json", qa_report)
        ctx.project_memory.set(task.project_id, "qa_report_path", rel_path)

        if not passed:
            ctx.echo.notify_failure(
                sender="SENTINEL",
                project_id=task.project_id,
                error_summary=f"QA failed with {len(defects)} defect(s): {'; '.join(defects)}",
            )
            return AgentExecutionResult(
                success=False,
                summary=f"SENTINEL QA detected {len(defects)} defect(s).",
                output_files=[rel_path],
                error="; ".join(defects),
            )

        summary = f"SENTINEL verified all {len(checks)} project artifacts on disk with 0 defects."
        self._record_completion_memory(ctx, task, [rel_path], summary)
        self._communicate_handoff(
            ctx,
            task.project_id,
            "PUBLISHER",
            "QA verification passed. Prepare distribution package (awaiting explicit user approval).",
            [rel_path],
            task.task_id,
        )
        return AgentExecutionResult(success=True, summary=summary, output_files=[rel_path], handoff_to="PUBLISHER")
