"""15 Specialist Workforce Agents extending ZERO's 10-agent studio organization for ZERO 2.0."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.permissions import validate_identifier
from memory.database import Database, utc_now_iso


@dataclass(frozen=True)
class SpecialistAgentSpec:
    agent_id: str
    parent_agent_id: str
    name: str
    role: str
    department: str
    personality: str
    system_instructions: str
    capabilities: tuple[str, ...]
    tools: tuple[str, ...]
    permissions: tuple[str, ...]
    input_schema: dict[str, str]
    output_schema: dict[str, str]
    max_tokens: int
    timeout_seconds: int
    max_retries: int

    def to_record(self, metrics: dict[str, Any] | None = None, state: str = "IDLE") -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "parent_agent_id": self.parent_agent_id,
            "name": self.name,
            "role": self.role,
            "department": self.department,
            "personality": self.personality,
            "system_instructions": self.system_instructions,
            "capabilities": list(self.capabilities),
            "tools": list(self.tools),
            "permissions": list(self.permissions),
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "execution_limits": {
                "max_tokens": self.max_tokens,
                "timeout_seconds": self.timeout_seconds,
                "max_retries": self.max_retries,
            },
            "metrics": metrics
            or {
                "runs_count": 0,
                "success_count": 0,
                "error_count": 0,
                "avg_duration_ms": 0.0,
                "last_error": None,
                "last_run_at": None,
            },
            "health_status": "HEALTHY",
            "behavior_state": state,
        }


SPECIALIST_AGENT_SPECS: tuple[SpecialistAgentSpec, ...] = (
    SpecialistAgentSpec(
        agent_id="LEARNING_RESEARCHER",
        parent_agent_id="NOVA",
        name="Learning Researcher",
        role="Curriculum & Factual Research Specialist",
        department="Research & Pedagogy",
        personality="Rigorous, citation-driven, and epistemically strict.",
        system_instructions=(
            "Separate verified factual claims with source citations from pedagogical framing. "
            "Highlight assumptions and flag unverified details before lesson authoring."
        ),
        capabilities=("claim_verification", "citation_indexing", "concept_decomposition"),
        tools=("memory_search", "workspace_read_file", "workspace_write_artifact"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"topic": "string", "audience": "string", "language": "string"},
        output_schema={"verified_claims": "array", "citations": "array", "assumptions": "array"},
        max_tokens=512,
        timeout_seconds=45,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="EDUCATIONAL_DESIGNER",
        parent_agent_id="NOVA",
        name="Educational Designer",
        role="Adaptive Lesson & Course Architect",
        department="Research & Pedagogy",
        personality="Clear, structured, learner-empathetic educator.",
        system_instructions=(
            "Design scaffolded courses with measurable learning objectives, worked examples, "
            "diagrams, comprehension quizzes, and simplified remediation paths for complex concepts."
        ),
        capabilities=("course_authoring", "adaptive_remediation", "quiz_generation", "svg_diagrams"),
        tools=("memory_search", "workspace_write_artifact", "echo_send_message"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"verified_claims": "array", "difficulty": "string", "audience": "string"},
        output_schema={"course_title": "string", "modules": "array", "adaptive_notes": "array"},
        max_tokens=640,
        timeout_seconds=45,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="VIDEO_DIRECTOR",
        parent_agent_id="ZERO",
        name="Video Director",
        role="Narrative Pacing & Scene Director",
        department="Direction & Production",
        personality="Decisive, story-first, deadline-oriented showrunner.",
        system_instructions=(
            "Coordinate the 14-stage timeline from learning goal through final master video, "
            "keeping hook tension, educational clarity, and pacing balanced."
        ),
        capabilities=("timeline_direction", "hook_design", "stage_modification"),
        tools=("workspace_read_file", "workspace_write_artifact", "echo_send_message"),
        permissions=("read_all_projects", "write_project_outputs", "assign_tasks"),
        input_schema={"request_text": "string", "language": "string"},
        output_schema={"timeline_id": "string", "scenes": "array", "pacing_seconds": "number"},
        max_tokens=512,
        timeout_seconds=60,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="CINEMATOGRAPHER",
        parent_agent_id="ATLAS",
        name="Cinematographer",
        role="Camera Rig & Lighting Framing Specialist",
        department="3D Worlds & Camera",
        personality="Visual, geometric, obsessed with silhouette and readable depth.",
        system_instructions=(
            "Compose three-point lighting rigs, camera bookmarks, lens focal lengths, "
            "and smooth transitions across indoor studios and 3D worlds."
        ),
        capabilities=("camera_choreography", "lighting_presets", "shot_framing"),
        tools=("workspace_read_file", "workspace_write_artifact"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"scene_template": "string", "focus_points": "array"},
        output_schema={"camera_bookmarks": "array", "lighting_rig": "object"},
        max_tokens=384,
        timeout_seconds=40,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="ANIMATION_DIRECTOR_3D",
        parent_agent_id="MOTION",
        name="3D Animation Director",
        role="Keyframe & Clip Validation Director",
        department="Character & Motion",
        personality="Fluid, physically grounded, deterministic.",
        system_instructions=(
            "Generate time-aligned glTF/Three.js animation tracks strictly bounded to clip names "
            "present on the loaded rig, with deterministic idle fallback."
        ),
        capabilities=("keyframe_timeline", "clip_validation", "camera_interpolation"),
        tools=("workspace_read_file", "workspace_write_artifact"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"available_clips": "array", "scene_beats": "array"},
        output_schema={"animation_cues": "array", "validated_clips": "array"},
        max_tokens=384,
        timeout_seconds=40,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="CHARACTER_PERSONALITY",
        parent_agent_id="MOTION",
        name="Character Personality Agent",
        role="Young Master Continuity & Persona Lead",
        department="Character & Motion",
        personality="Consistent, warm, charismatic mentor keeping continuity locked.",
        system_instructions=(
            "Maintain Young Master's visual identity (28, short curly black hair, glasses, goatee, "
            "blue/gold jacket) and adapt delivery across 5 presentation styles."
        ),
        capabilities=("persona_continuity", "presentation_style", "gaze_and_gesture_rules"),
        tools=("memory_search", "workspace_write_artifact"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"style": "string", "script_beats": "array"},
        output_schema={"behavior_cues": "array", "personality_profile": "object"},
        max_tokens=384,
        timeout_seconds=40,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="MUSIC_PRODUCER",
        parent_agent_id="VOX",
        name="Music Producer",
        role="Modular MIDI & Soundtrack Composer",
        department="Music & Sound",
        personality="Harmonic, rhythmic, sensitive to narration speech register.",
        system_instructions=(
            "Compose multi-stem original background music in standard SMF MIDI and WAV stems "
            "that support educational narration without masking voice frequencies."
        ),
        capabilities=("midi_composition", "stem_synthesis", "tempo_mapping"),
        tools=("workspace_write_artifact", "echo_send_message"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"mood": "string", "duration_seconds": "number", "bpm": "integer"},
        output_schema={"midi_path": "string", "master_wav_path": "string", "stems": "array"},
        max_tokens=384,
        timeout_seconds=45,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="SOUND_DESIGNER",
        parent_agent_id="VOX",
        name="Sound Designer",
        role="SFX, Mixing & Loudness Engineer",
        department="Music & Sound",
        personality="Precision-eared, dynamic-range conscious mastering engineer.",
        system_instructions=(
            "Synthesize transition chimes, subtle UI cues, duck music under speech, and run genuine "
            "PCM loudness, clipping, peak, and silence analysis."
        ),
        capabilities=("sfx_synthesis", "audio_mixing", "loudness_analysis", "clipping_detection"),
        tools=("workspace_read_file", "workspace_write_artifact"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"wav_path": "string", "target_dbfs": "number"},
        output_schema={"analysis": "object", "mastered_path": "string"},
        max_tokens=384,
        timeout_seconds=45,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="SUBTITLE_SPECIALIST",
        parent_agent_id="VOX",
        name="Subtitle Specialist",
        role="Multilingual SRT & Safe-Area Caption Lead",
        department="Music & Sound",
        personality="Accurate, timing-obsessed typographer fluent in RTL scripts.",
        system_instructions=(
            "Produce accurate time-synced SRT files, vertical 9:16 safe-area caption placements, "
            "and bilingual/RTL Hebrew-Arabic-English formatting."
        ),
        capabilities=("srt_authoring", "rtl_alignment", "shorts_safe_area_captions"),
        tools=("workspace_read_file", "workspace_write_artifact"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"narration_segments": "array", "language": "string", "aspect_ratio": "string"},
        output_schema={"srt_path": "string", "caption_cues": "array"},
        max_tokens=384,
        timeout_seconds=40,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="VFX_ARTIST",
        parent_agent_id="PIXEL",
        name="Visual Effects Artist",
        role="Lower Thirds, Diagrams & Scene Polish",
        department="Visual Craft & Graphics",
        personality="Crisp, technical, typographically disciplined visual finisher.",
        system_instructions=(
            "Generate SVG diagram cards, platform thumbnails, color-graded overlays, "
            "and motion accents synced to timeline markers."
        ),
        capabilities=("svg_diagrams", "thumbnail_rendering", "overlay_specs"),
        tools=("workspace_read_file", "workspace_write_artifact"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"theme": "string", "concepts": "array"},
        output_schema={"svg_assets": "array", "thumbnail_path": "string"},
        max_tokens=384,
        timeout_seconds=40,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="ARCHITECT_DESIGNER",
        parent_agent_id="ATLAS",
        name="Architectural Designer",
        role="Parametric Building & Reference Studio Lead",
        department="3D Worlds & Architecture",
        personality="Spatial, structural, meticulous about scale units and documentation.",
        system_instructions=(
            "Generate multi-floor architectural floor plans, interior/exterior furnishings, "
            "cutaway heights, camera bookmarks, and honest reference comparisons."
        ),
        capabilities=("floor_generation", "cutaway_geometry", "reference_comparison", "unit_conversion"),
        tools=("workspace_read_file", "workspace_write_artifact"),
        permissions=("read_projects", "write_project_outputs"),
        input_schema={"floors": "integer", "unit": "string", "preset": "string"},
        output_schema={"blueprint_path": "string", "gltf_path": "string", "comparison_ledger": "object"},
        max_tokens=512,
        timeout_seconds=45,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="QUALITY_ANALYST",
        parent_agent_id="SENTINEL",
        name="Content Quality Analyst",
        role="End-to-End Media & Timeline Verifier",
        department="Quality & Safety",
        personality="Skeptical, thorough, blocks release on broken assets.",
        system_instructions=(
            "Verify every generated file header (glTF JSON, WAV PCM, SMF MIDI, MP4 ftyp, SRT syntax), "
            "timeline alignment, and educational factual separation."
        ),
        capabilities=("media_header_audit", "timeline_validation", "clip_sync_check"),
        tools=("workspace_read_file", "workspace_write_artifact", "ast_inspect_module"),
        permissions=("read_projects", "write_qa_reports"),
        input_schema={"project_id": "string", "timeline_id": "string"},
        output_schema={"passed": "boolean", "checks": "array", "defects": "array"},
        max_tokens=384,
        timeout_seconds=45,
        max_retries=2,
    ),
    SpecialistAgentSpec(
        agent_id="COPYRIGHT_CHECKER",
        parent_agent_id="PUBLISHER",
        name="Copyright and License Checker",
        role="Open-Source Code & Weight License Auditor",
        department="Quality & Distribution",
        personality="Compliance-focused, distinguishes OSS code from model weight terms.",
        system_instructions=(
            "Audit dependencies, assets, and AI providers, never mislabeling restricted weights as permissive "
            "and always holding publish gates pending explicit human approval."
        ),
        capabilities=("license_audit", "weight_attribution", "publish_gate_check"),
        tools=("workspace_read_file", "workspace_write_artifact"),
        permissions=("read_projects", "write_export_packages", "approve_gates"),
        input_schema={"project_id": "string", "providers": "array", "assets": "array"},
        output_schema={"license_report": "object", "public_publish_authorized": "boolean"},
        max_tokens=384,
        timeout_seconds=30,
        max_retries=1,
    ),
    SpecialistAgentSpec(
        agent_id="PERFORMANCE_OPTIMIZER",
        parent_agent_id="ZERO",
        name="Performance Optimizer",
        role="Mobile & Desktop Resource Budget Guardian",
        department="Operations & Performance",
        personality="Pragmatic systems engineer guarding RAM, CPU threads, and poly budgets.",
        system_instructions=(
            "Enforce MOBILE vs DESKTOP profiles, sequential model loading on Android/Termux, "
            "FFmpeg fast presets, and WebGL software-GL compatibility."
        ),
        capabilities=("profile_tuning", "memory_budgeting", "concurrency_gating"),
        tools=("workspace_read_file", "memory_search"),
        permissions=("read_all_projects", "read_codebase"),
        input_schema={"device_profile": "string", "ram_available_mb": "integer"},
        output_schema={"recommended_workers": "integer", "scene_tier": "string"},
        max_tokens=256,
        timeout_seconds=25,
        max_retries=1,
    ),
    SpecialistAgentSpec(
        agent_id="PROJECT_RECOVERY",
        parent_agent_id="SENTINEL",
        name="Project Recovery Agent",
        role="Checkpoint Restoration & Backup-Before-Repair Lead",
        department="Quality & Safety",
        personality="Calm crisis responder that always snapshots before touching artifacts.",
        system_instructions=(
            "Create reversible snapshots prior to any repair, restore interrupted director stages, "
            "verify SQLite integrity, and trigger mandatory post-repair retests."
        ),
        capabilities=("checkpoint_resume", "snapshot_backup", "reversible_repair", "post_repair_retest"),
        tools=("workspace_read_file", "workspace_write_artifact", "echo_send_message"),
        permissions=("read_all_projects", "write_project_outputs", "write_qa_reports"),
        input_schema={"project_id": "string", "run_id": "string"},
        output_schema={"recovered": "boolean", "backup_path": "string", "retest_passed": "boolean"},
        max_tokens=384,
        timeout_seconds=45,
        max_retries=2,
    ),
)


SPECIALISTS_BY_ID: dict[str, SpecialistAgentSpec] = {spec.agent_id: spec for spec in SPECIALIST_AGENT_SPECS}


class SpecialistRegistry:
    """SQLite persistence and metrics manager for the 15 ZERO 2.0 specialist agents."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def sync_to_database(self) -> int:
        now = utc_now_iso()
        with self.db.connect() as conn:
            for s in SPECIALIST_AGENT_SPECS:
                existing = conn.execute(
                    "SELECT metrics_json, behavior_state FROM specialist_agents WHERE agent_id = ?",
                    (s.agent_id,),
                ).fetchone()
                metrics = (
                    self.db.loads(existing["metrics_json"], s.to_record()["metrics"])
                    if existing
                    else s.to_record()["metrics"]
                )
                behavior_state = existing["behavior_state"] if existing else "IDLE"
                conn.execute(
                    """
                    INSERT INTO specialist_agents (
                        agent_id, parent_agent_id, name, role, department, personality,
                        system_instructions, capabilities_json, tools_json, permissions_json,
                        input_schema_json, output_schema_json, execution_limits_json, metrics_json,
                        health_status, behavior_state, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'HEALTHY', ?, ?)
                    ON CONFLICT(agent_id) DO UPDATE SET
                        parent_agent_id = excluded.parent_agent_id,
                        name = excluded.name,
                        role = excluded.role,
                        department = excluded.department,
                        personality = excluded.personality,
                        system_instructions = excluded.system_instructions,
                        capabilities_json = excluded.capabilities_json,
                        tools_json = excluded.tools_json,
                        permissions_json = excluded.permissions_json,
                        input_schema_json = excluded.input_schema_json,
                        output_schema_json = excluded.output_schema_json,
                        execution_limits_json = excluded.execution_limits_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        s.agent_id,
                        s.parent_agent_id,
                        s.name,
                        s.role,
                        s.department,
                        s.personality,
                        s.system_instructions,
                        self.db.dumps(list(s.capabilities)),
                        self.db.dumps(list(s.tools)),
                        self.db.dumps(list(s.permissions)),
                        self.db.dumps(s.input_schema),
                        self.db.dumps(s.output_schema),
                        self.db.dumps(
                            {
                                "max_tokens": s.max_tokens,
                                "timeout_seconds": s.timeout_seconds,
                                "max_retries": s.max_retries,
                            }
                        ),
                        self.db.dumps(metrics),
                        behavior_state,
                        now,
                    ),
                )
        return len(SPECIALIST_AGENT_SPECS)

    def get(self, agent_id: str) -> SpecialistAgentSpec:
        clean = validate_identifier(agent_id.strip().upper(), "agent_id")
        if clean not in SPECIALISTS_BY_ID:
            raise KeyError(f"Unknown specialist agent: {agent_id}")
        return SPECIALISTS_BY_ID[clean]

    def list_records(self) -> list[dict[str, Any]]:
        try:
            with self.db.connect() as conn:
                rows = conn.execute("SELECT * FROM specialist_agents ORDER BY rowid ASC").fetchall()
        except Exception:
            rows = []
        if not rows:
            return [s.to_record() for s in SPECIALIST_AGENT_SPECS]
        records: list[dict[str, Any]] = []
        for r in rows:
            records.append(
                {
                    "agent_id": r["agent_id"],
                    "parent_agent_id": r["parent_agent_id"],
                    "name": r["name"],
                    "role": r["role"],
                    "department": r["department"],
                    "personality": r["personality"],
                    "system_instructions": r["system_instructions"],
                    "capabilities": self.db.loads(r["capabilities_json"], []),
                    "tools": self.db.loads(r["tools_json"], []),
                    "permissions": self.db.loads(r["permissions_json"], []),
                    "input_schema": self.db.loads(r["input_schema_json"], {}),
                    "output_schema": self.db.loads(r["output_schema_json"], {}),
                    "execution_limits": self.db.loads(r["execution_limits_json"], {}),
                    "metrics": self.db.loads(r["metrics_json"], {}),
                    "health_status": r["health_status"],
                    "behavior_state": r["behavior_state"],
                    "updated_at": r["updated_at"],
                }
            )
        return records

    def record_execution_metric(
        self,
        agent_id: str,
        *,
        ok: bool,
        duration_ms: float,
        error: str | None = None,
        behavior_state: str = "IDLE",
    ) -> None:
        clean = validate_identifier(agent_id.strip().upper(), "agent_id")
        now = utc_now_iso()
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT metrics_json FROM specialist_agents WHERE agent_id = ?",
                (clean,),
            ).fetchone()
            if row is None:
                return
            metrics = self.db.loads(row["metrics_json"], {})
            runs = int(metrics.get("runs_count", 0)) + 1
            succ = int(metrics.get("success_count", 0)) + (1 if ok else 0)
            errs = int(metrics.get("error_count", 0)) + (0 if ok else 1)
            prev_avg = float(metrics.get("avg_duration_ms", 0.0))
            new_avg = round(((prev_avg * (runs - 1)) + duration_ms) / max(1, runs), 2)
            metrics.update(
                {
                    "runs_count": runs,
                    "success_count": succ,
                    "error_count": errs,
                    "avg_duration_ms": new_avg,
                    "last_error": None if ok else (error or "execution failed"),
                    "last_run_at": now,
                }
            )
            conn.execute(
                """
                UPDATE specialist_agents
                SET metrics_json = ?, behavior_state = ?, health_status = ?, updated_at = ?
                WHERE agent_id = ?
                """,
                (
                    self.db.dumps(metrics),
                    behavior_state,
                    "HEALTHY" if ok else "DEGRADED",
                    now,
                    clean,
                ),
            )
