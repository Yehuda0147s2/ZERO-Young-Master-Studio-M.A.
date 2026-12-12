"""Unit tests for ZERO v2.0.0 autonomous ecosystem modules."""

from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

STUDIO_ROOT = Path(__file__).resolve().parents[2]
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from audio.music_studio import MusicAudioStudio, analyze_wav_file
from character.intelligence import (
    DEFAULT_LOADED_RIG_CLIPS,
    PRESENTATION_STYLES,
    CharacterIntelligenceController,
)
from core.agent_orchestrator_v2 import AgentStepSpec
from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from core.permissions import SecurityViolationError
from learning.course_engine import EducationalCourseEngine
from world.architecture_studio import ArchitectureStudioPro
from world.templates import SCENE_TEMPLATES, WorldTemplateBuilder


class TestV200EcosystemModules(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = load_config(root_override=self.root)
        self.orch = ZeroOrchestrator(self.config)
        self.orch.initialize_studio()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_workforce_25_agents_and_dag_concurrency_policies(self) -> None:
        summary = self.orch.agent_orchestrator_v2.workforce_summary()
        self.assertEqual(summary["core_count"], 10)
        self.assertEqual(summary["specialist_count"], 15)
        self.assertEqual(summary["total_workforce"], 25)

        proj = self.orch.projects.create_project("DAG Contract Test")
        steps = [
            AgentStepSpec(
                step_id="step_research",
                agent_id="LEARNING_RESEARCHER",
                depends_on=(),
                payload={"topic": "AI", "audience": "students", "language": "en"},
                required_permission="write_project_outputs",
                handler=lambda p: {"verified": [p["topic"]]},
            ),
            AgentStepSpec(
                step_id="step_design",
                agent_id="EDUCATIONAL_DESIGNER",
                depends_on=("step_research",),
                payload={"verified_claims": ["AI"], "difficulty": "beginner", "audience": "students"},
                required_permission="write_project_outputs",
                handler=lambda p: {"modules": 2, "upstream_keys": sorted(p["_upstream"].keys())},
            ),
        ]

        # Test MOBILE sequential enforcement (workers=1)
        with mock.patch.object(
            self.orch.models.resources,
            "snapshot",
            return_value={"device_profile": "MOBILE", "safe_concurrent_workers": 4},
        ):
            mobile_res = self.orch.agent_orchestrator_v2.execute_dag(
                project_id=proj.project_id,
                steps=steps,
                correlation_id="corr-mobile",
            )
            self.assertEqual(mobile_res["concurrency_workers"], 1)
            self.assertEqual(mobile_res["steps_executed"], 2)
            self.assertEqual(mobile_res["outputs"]["step_design"]["upstream_keys"], ["step_research"])

        # Test DESKTOP multi-worker policy
        with mock.patch.object(
            self.orch.models.resources,
            "snapshot",
            return_value={"device_profile": "DESKTOP", "safe_concurrent_workers": 3},
        ):
            desktop_res = self.orch.agent_orchestrator_v2.execute_dag(
                project_id=proj.project_id,
                steps=steps,
                correlation_id="corr-desktop",
            )
            self.assertEqual(desktop_res["concurrency_workers"], 3)

        # Permission enforcement + missing schema key rejection
        bad_perm = [
            AgentStepSpec(
                step_id="bad_perm",
                agent_id="LEARNING_RESEARCHER",
                depends_on=(),
                payload={"topic": "AI", "audience": "students", "language": "en"},
                required_permission="approve_gates",
                handler=lambda p: {},
            )
        ]
        with self.assertRaises(SecurityViolationError):
            self.orch.agent_orchestrator_v2.execute_dag(
                project_id=proj.project_id, steps=bad_perm, correlation_id="corr-bad-perm"
            )

        bad_schema = [
            AgentStepSpec(
                step_id="bad_schema",
                agent_id="LEARNING_RESEARCHER",
                depends_on=(),
                payload={"topic": "AI"},
                required_permission="read_projects",
                handler=lambda p: {},
            )
        ]
        with self.assertRaises(ValueError):
            self.orch.agent_orchestrator_v2.execute_dag(
                project_id=proj.project_id, steps=bad_schema, correlation_id="corr-bad-schema"
            )

    def test_young_master_character_styles_and_strict_clip_fallback(self) -> None:
        self.assertEqual(len(PRESENTATION_STYLES), 5)
        ctrl = CharacterIntelligenceController()
        invalid = ctrl.select_clip("backflip_invalid")
        self.assertTrue(invalid["fallback_used"])
        self.assertEqual(invalid["selected_clip"], "idle_stance")

        empty_ctrl = CharacterIntelligenceController(available_clips=[])
        static_res = empty_ctrl.select_clip("intro_wave_welcome")
        self.assertTrue(static_res["fallback_used"])
        self.assertEqual(static_res["selected_clip"], "static_neutral_pose")

        timeline = ctrl.plan_timeline_behavior(
            scenes=[
                {"scene_id": "S1", "beat_type": "intro", "duration_seconds": 3.0},
                {"scene_id": "S2", "beat_type": "diagram", "has_diagram": True, "duration_seconds": 4.0},
                {"scene_id": "S3", "beat_type": "key_fact", "duration_seconds": 3.0},
                {"scene_id": "S4", "beat_type": "outro", "duration_seconds": 2.0},
            ],
            style_id="technology_presenter",
            language="he",
        )
        self.assertTrue(timeline["all_clips_valid"])
        self.assertTrue(all(c["clip_name"] in DEFAULT_LOADED_RIG_CLIPS for c in timeline["cues"]))
        self.assertTrue(all(c["rtl_cue_alignment"] for c in timeline["cues"]))

    def test_music_studio_midi_stems_and_pcm_clipping_analyzer(self) -> None:
        studio = MusicAudioStudio()
        out_dir = self.root / "music_test"
        res = studio.compose_soundtrack(
            outputs_dir=out_dir,
            seed_text="Neural Architecture",
            mood="tech_focus",
            duration_seconds=6.0,
        )
        self.assertTrue(res["midi_file"].is_file())
        self.assertEqual(res["midi_file"].read_bytes()[:4], b"MThd")
        self.assertEqual(len(res["stems"]), 3)
        for s in res["stems"]:
            self.assertTrue(s.is_file())
            self.assertEqual(s.read_bytes()[:4], b"RIFF")
        self.assertFalse(res["analysis"]["clipping_detected"])
        self.assertGreater(res["analysis"]["duration_seconds"], 5.5)

        # Synthetic clipped WAV check
        clipped_wav = out_dir / "clipped.wav"
        frames = bytearray(200 * 2)
        for i in range(200):
            struct.pack_into("<h", frames, i * 2, 32760 if i % 2 == 0 else -32760)
        with wave.open(str(clipped_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(8000)
            wf.writeframes(bytes(frames))
        clipped_analysis = analyze_wav_file(clipped_wav)
        self.assertTrue(clipped_analysis["clipping_detected"])
        self.assertEqual(clipped_analysis["clipping_samples"], 200)

    def test_educational_course_engine_claims_quiz_and_svg(self) -> None:
        engine = EducationalCourseEngine(self.orch.db)
        out_dir = self.root / "course_test"
        course = engine.generate_course(
            root_dir=self.root,
            outputs_dir=out_dir,
            topic="Backpropagation Algorithms",
            difficulty="beginner",
            language="en",
        )
        self.assertGreaterEqual(len(course["objectives"]), 3)
        self.assertGreaterEqual(len(course["modules"]), 2)
        self.assertGreaterEqual(len(course["verified_claims"]), 2)
        self.assertEqual(course["adaptive_notes"][0]["complexity_flag"], "high")
        self.assertTrue(course["epistemic_separation"]["generated_explanations_labeled"])
        for mod in course["modules"]:
            lesson = mod["lessons"][0]
            svg_file = self.root / lesson["diagram_svg"]
            self.assertTrue(svg_file.is_file())
            self.assertIn("<svg", svg_file.read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(lesson["quiz"]), 1)

    def test_world_templates_10_and_architecture_studio_pro(self) -> None:
        self.assertEqual(len(SCENE_TEMPLATES), 10)
        builder = WorldTemplateBuilder(self.orch.db)
        for tpl_id in SCENE_TEMPLATES:
            doc, stats = builder.build_template_gltf(tpl_id, title=f"Title {tpl_id}")
            self.assertEqual(doc["asset"]["version"], "2.0")
            self.assertGreater(stats["nodes_count"], 1)

        arch = ArchitectureStudioPro()
        out_dir = self.root / "arch_test"
        spec = arch.generate_presentation(
            root_dir=self.root,
            outputs_dir=out_dir,
            project_name="Solar Civic Annex",
            floors=5,
            unit="ft",
            lighting_mode="sunset",
            active_floor=3,
            cutaway_enabled=True,
            primary_material="brushed_steel",
        )
        self.assertEqual(len(spec["floors"]), 5)
        self.assertEqual(spec["unit"], "ft")
        self.assertIn("ft", spec["dimensions_display"]["total_height"])
        self.assertEqual(spec["lighting_mode"], "sunset")
        self.assertGreaterEqual(len(spec["camera_bookmarks"]), 4)
        self.assertTrue((self.root / spec["gltf_path"]).is_file())
        self.assertTrue((self.root / spec["presentation_html_path"]).is_file())
        comp = spec["reference_comparison"]
        for required_key in ("verified", "estimated", "missing", "assumptions", "client_approval"):
            self.assertIn(required_key, comp)
        self.assertFalse(comp["client_approval"]["approved"])

    def test_provider_ecosystem_9_categories_and_project_lifecycle(self) -> None:
        cat = self.orch.ecosystem_providers.catalog(probe_network=False)
        self.assertEqual(
            set(cat["categories_covered"]),
            {"llm", "tts", "stt", "music", "image", "video", "3d", "animation", "research"},
        )
        for p in cat["providers"]:
            self.assertIn("code_license", p)
            self.assertIn("weight_license", p)

        # Project lifecycle: tag, version, duplicate, archive/unarchive, backup & restore, search
        proj = self.orch.projects.create_project("Lifecycle Master", objective="Test lifecycle features")
        out = self.root / proj.workspace_path / "outputs" / "note.txt"
        out.write_text("hello lifecycle", encoding="utf-8")
        tags = self.orch.projects.add_tag(proj.project_id, "Education Tech")
        self.assertIn("education_tech", tags)
        ver = self.orch.projects.save_version(proj.project_id, summary="V1 ready")
        self.assertEqual(ver["version_number"], 1)

        dup = self.orch.projects.duplicate_project(proj.project_id)
        self.assertNotEqual(dup.project_id, proj.project_id)
        self.assertTrue((self.root / dup.workspace_path / "outputs" / "note.txt").is_file())

        self.orch.projects.set_archived(proj.project_id, True)
        unarchived_search = self.orch.projects.search_projects(query="Lifecycle", include_archived=False)
        self.assertFalse(any(p["project_id"] == proj.project_id for p in unarchived_search))
        self.orch.projects.set_archived(proj.project_id, False)

        backup_info = self.orch.projects.export_backup_bundle(proj.project_id)
        restored = self.orch.projects.restore_backup_bundle(backup_info["backup_path"])
        self.assertTrue((self.root / restored.workspace_path / "outputs" / "note.txt").is_file())
        self.assertIn("education_tech", self.orch.projects.list_tags(restored.project_id))


if __name__ == "__main__":
    unittest.main()
