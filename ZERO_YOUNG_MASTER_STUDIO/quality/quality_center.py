"""ZeroQualityCenter — Comprehensive system, asset, audio, animation, timeline, SQLite audit & backup-before-repair."""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from audio.music_studio import MusicAudioStudio, analyze_wav_file
from character.intelligence import DEFAULT_LOADED_RIG_CLIPS
from core.config import ZeroConfig
from core.permissions import resolve_confined_path, validate_identifier
from memory.database import Database, utc_now_iso
from world.studio_scene import build_studio_gltf


class ZeroQualityCenter:
    """Performs automated checks, creates backups prior to reversible auto-repair, and re-tests after repair."""

    def __init__(self, *, config: ZeroConfig, db: Database) -> None:
        self.config = config
        self.db = db

    def audit_system_and_projects(self, *, project_id: str | None = None) -> dict[str, Any]:
        checks: list[dict[str, Any]] = []

        # 1. Dependency checks
        ffmpeg_bin = shutil.which("ffmpeg")
        checks.append(
            {
                "name": "dependencies_core",
                "category": "dependencies",
                "ok": True,
                "detail": f"python3 ok; ffmpeg={'installed' if ffmpeg_bin else 'missing (optional)'}",
            }
        )

        # 2. SQLite database integrity check
        integrity_ok = False
        integrity_msg = "not checked"
        try:
            with self.db.connect() as conn:
                row = conn.execute("PRAGMA quick_check;").fetchone()
                integrity_msg = str(row[0]) if row else "unknown"
                integrity_ok = integrity_msg.lower() == "ok"
        except Exception as exc:
            integrity_msg = str(exc)
        checks.append(
            {
                "name": "sqlite_integrity",
                "category": "database",
                "ok": integrity_ok,
                "detail": integrity_msg,
            }
        )

        # 3. Project-specific file, glTF, audio, MIDI, animation, timeline, export verification
        if project_id:
            validate_identifier(project_id, "project_id")
            project_dir = resolve_confined_path(self.config.projects_dir, project_id)
            outputs_dir = project_dir / "outputs"
            checks.extend(self._audit_project_outputs(project_id, outputs_dir, ffmpeg_present=bool(ffmpeg_bin)))

        passed = all(c["ok"] for c in checks)
        audit_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
        now = utc_now_iso()
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO quality_audits (
                    audit_id, scope, project_id, passed, checks_json, repairs_json, retest_passed, backup_path, created_at
                ) VALUES (?, ?, ?, ?, ?, '[]', NULL, NULL, ?)
                """,
                (
                    audit_id,
                    "project" if project_id else "system",
                    project_id,
                    1 if passed else 0,
                    self.db.dumps(checks),
                    now,
                ),
            )
        return {
            "audit_id": audit_id,
            "scope": "project" if project_id else "system",
            "project_id": project_id,
            "passed": passed,
            "checks": checks,
            "failed_checks": [c for c in checks if not c["ok"]],
            "created_at": now,
        }

    def _audit_project_outputs(
        self,
        project_id: str,
        outputs_dir: Path,
        *,
        ffmpeg_present: bool,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        outputs_exists = outputs_dir.is_dir()
        results.append(
            {
                "name": "outputs_directory_exists",
                "category": "files",
                "ok": outputs_exists,
                "detail": str(outputs_dir.relative_to(self.config.root_dir)) if outputs_exists else "Missing outputs/",
            }
        )
        if not outputs_exists:
            return results

        # glTF check
        gltf_candidates = sorted(outputs_dir.glob("*.gltf"))
        if gltf_candidates:
            gltf_file = gltf_candidates[0]
            gltf_ok = False
            detail = "invalid glTF"
            try:
                parsed = json.loads(gltf_file.read_text(encoding="utf-8"))
                gltf_ok = parsed.get("asset", {}).get("version") == "2.0" and len(parsed.get("nodes", [])) > 0
                detail = f"{gltf_file.name}: {len(parsed.get('nodes', []))} nodes"
            except Exception as exc:
                detail = f"{gltf_file.name}: {exc}"
            results.append({"name": "gltf_asset_integrity", "category": "3d", "ok": gltf_ok, "detail": detail})
        else:
            results.append({"name": "gltf_asset_integrity", "category": "3d", "ok": False, "detail": "No .gltf asset found"})

        # WAV audio check
        wav_candidates = sorted(outputs_dir.glob("*.wav"))
        if wav_candidates:
            wav_file = outputs_dir / "06_soundtrack_master.wav" if (outputs_dir / "06_soundtrack_master.wav").is_file() else wav_candidates[0]
            try:
                analysis = analyze_wav_file(wav_file)
                wav_ok = analysis["duration_seconds"] > 0.5 and not analysis["clipping_detected"]
                results.append(
                    {
                        "name": "audio_wav_integrity",
                        "category": "audio",
                        "ok": wav_ok,
                        "detail": f"{wav_file.name}: dur={analysis['duration_seconds']}s rms={analysis['rms_dbfs']}dBFS clipping={analysis['clipping_detected']}",
                    }
                )
            except Exception as exc:
                results.append({"name": "audio_wav_integrity", "category": "audio", "ok": False, "detail": str(exc)})
        else:
            results.append({"name": "audio_wav_integrity", "category": "audio", "ok": False, "detail": "No .wav file found"})

        # MIDI check if 06_soundtrack.mid exists or timeline expects music
        midi_file = outputs_dir / "06_soundtrack.mid"
        if midi_file.is_file():
            raw = midi_file.read_bytes()[:4]
            results.append(
                {
                    "name": "midi_smf_integrity",
                    "category": "audio",
                    "ok": raw == b"MThd",
                    "detail": f"06_soundtrack.mid ({midi_file.stat().st_size} bytes)",
                }
            )

        # Character animation clip validation
        char_file = outputs_dir / "04_character_behavior.json"
        if char_file.is_file():
            try:
                cdata = json.loads(char_file.read_text(encoding="utf-8"))
                cues = cdata.get("cues", [])
                invalid = [c.get("clip_name") for c in cues if c.get("clip_name") not in DEFAULT_LOADED_RIG_CLIPS and c.get("clip_name") != "static_neutral_pose"]
                results.append(
                    {
                        "name": "character_animation_clips",
                        "category": "animation",
                        "ok": len(cues) > 0 and len(invalid) == 0,
                        "detail": f"{len(cues)} cues verified (invalid={invalid})",
                    }
                )
            except Exception as exc:
                results.append({"name": "character_animation_clips", "category": "animation", "ok": False, "detail": str(exc)})

        # Shared timeline verification
        tl_file = outputs_dir / "14_shared_timeline.json"
        if tl_file.is_file():
            try:
                tl = json.loads(tl_file.read_text(encoding="utf-8"))
                scenes = tl.get("tracks", {}).get("scenes", [])
                results.append(
                    {
                        "name": "shared_timeline_sync",
                        "category": "timeline",
                        "ok": len(scenes) >= 1 and float(tl.get("duration_seconds", 0)) > 0,
                        "detail": f"{len(scenes)} timeline scenes, duration={tl.get('duration_seconds')}s",
                    }
                )
            except Exception as exc:
                results.append({"name": "shared_timeline_sync", "category": "timeline", "ok": False, "detail": str(exc)})

        # MP4 Export check when ffmpeg present
        mp4_candidates = [p for p in outputs_dir.glob("*.mp4") if p.is_file()]
        if mp4_candidates:
            mp4 = outputs_dir / "06_master_video.mp4" if (outputs_dir / "06_master_video.mp4").is_file() else mp4_candidates[0]
            hdr = mp4.read_bytes()[:16]
            results.append(
                {
                    "name": "mp4_export_header",
                    "category": "export",
                    "ok": b"ftyp" in hdr and mp4.stat().st_size > 1000,
                    "detail": f"{mp4.name}: {mp4.stat().st_size} bytes",
                }
            )
        elif ffmpeg_present:
            results.append({"name": "mp4_export_header", "category": "export", "ok": False, "detail": "Expected .mp4 render not found"})

        return results

    def repair_project_with_backup(self, project_id: str) -> dict[str, Any]:
        """Snapshot project artifacts before executing limited reversible repairs, then mandatory retest."""
        validate_identifier(project_id, "project_id")
        project_dir = resolve_confined_path(self.config.projects_dir, project_id)
        outputs_dir = project_dir / "outputs"
        outputs_dir.mkdir(parents=True, exist_ok=True)

        # Mandatory pre-repair backup snapshot
        stamp = utc_now_iso().replace(":", "-").replace("+", "_")
        backup_dir = project_dir / "backups" / f"repair_{stamp}"
        backup_dir.mkdir(parents=True, exist_ok=True)
        backed_up_files: list[str] = []
        for item in outputs_dir.iterdir():
            if item.is_file():
                shutil.copy2(item, backup_dir / item.name)
                backed_up_files.append(item.name)

        pre_audit = self.audit_system_and_projects(project_id=project_id)
        repairs: list[dict[str, Any]] = []
        failed_names = {c["name"] for c in pre_audit["failed_checks"]}

        # Limited reversible repairs for missing/broken glTF or missing/broken WAV/MIDI
        if "gltf_asset_integrity" in failed_names:
            gltf_target = outputs_dir / "03_studio_scene.gltf"
            gltf_doc, stats = build_studio_gltf(title=project_id, objective="Recovered 3D Studio Scene")
            gltf_target.write_text(json.dumps(gltf_doc, indent=2) + "\n", encoding="utf-8")
            repairs.append({"target": "03_studio_scene.gltf", "action": "regenerated_valid_gltf2", "nodes": stats["nodes_count"]})

        if "audio_wav_integrity" in failed_names:
            studio = MusicAudioStudio()
            res = studio.compose_soundtrack(outputs_dir=outputs_dir, seed_text=project_id, duration_seconds=8.0)
            repairs.append({"target": "06_soundtrack_master.wav", "action": "resynthesized_soundtrack_and_midi", "bpm": res["bpm"]})

        # Mandatory post-repair retest
        post_audit = self.audit_system_and_projects(project_id=project_id)
        audit_id = post_audit["audit_id"]
        rel_backup = str(backup_dir.relative_to(self.config.root_dir))
        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE quality_audits
                SET repairs_json = ?, retest_passed = ?, backup_path = ?
                WHERE audit_id = ?
                """,
                (self.db.dumps(repairs), 1 if post_audit["passed"] else 0, rel_backup, audit_id),
            )

        return {
            "audit_id": audit_id,
            "project_id": project_id,
            "backup_path": rel_backup,
            "backed_up_files": backed_up_files,
            "pre_repair_passed": pre_audit["passed"],
            "repairs_applied": repairs,
            "retest_passed": post_audit["passed"],
            "post_repair_checks": post_audit["checks"],
        }

    def list_audits(self) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM quality_audits ORDER BY created_at DESC LIMIT 25").fetchall()
        return [
            {
                "audit_id": r["audit_id"],
                "scope": r["scope"],
                "project_id": r["project_id"],
                "passed": bool(r["passed"]),
                "checks": self.db.loads(r["checks_json"], []),
                "repairs": self.db.loads(r["repairs_json"], []),
                "retest_passed": (bool(r["retest_passed"]) if r["retest_passed"] is not None else None),
                "backup_path": r["backup_path"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
