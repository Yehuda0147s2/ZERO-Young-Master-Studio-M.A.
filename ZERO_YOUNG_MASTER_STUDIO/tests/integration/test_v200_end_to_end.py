"""End-to-end integration tests for Director 14-stage flow, Hebrew RTL, Shorts Autopilot, Interrupt/Resume, and Quality Repair."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[2]
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from core.config import load_config
from core.orchestrator import ZeroOrchestrator


class TestV200EndToEndFlows(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = load_config(root_override=self.root)
        self.orch = ZeroOrchestrator(self.config)
        self.orch.initialize_studio()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_director_hebrew_rtl_full_14_stages_and_shorts_cache(self) -> None:
        has_ffmpeg = shutil.which("ffmpeg") is not None
        run = self.orch.director.produce(
            "Create a Hebrew educational video about artificial intelligence with three shorts"
        )
        self.assertEqual(run["status"], "COMPLETED")
        self.assertEqual(len(run["stages_completed"]), 14)

        artifacts = run["artifacts"]
        for key in (
            "research",
            "script",
            "gltf_scene",
            "character_behavior",
            "narration_spec",
            "midi",
            "soundtrack_wav",
            "subtitles",
            "shared_timeline",
            "qa_report",
            "shorts_manifest",
            "course_json",
            "review_package",
        ):
            self.assertIn(key, artifacts, f"Missing expected artifact key '{key}'")
            self.assertTrue((self.root / artifacts[key]).is_file(), f"Artifact file missing on disk: {artifacts[key]}")

        srt_text = (self.root / artifacts["subtitles"]).read_text(encoding="utf-8")
        self.assertIn("\u202b", srt_text)

        review = json.loads((self.root / artifacts["review_package"]).read_text(encoding="utf-8"))
        self.assertFalse(review["public_publish_authorized"])
        self.assertEqual(review["shorts_count"], 3)

        shorts_manifest = json.loads((self.root / artifacts["shorts_manifest"]).read_text(encoding="utf-8"))
        self.assertFalse(shorts_manifest["public_publish_authorized"])
        for v in shorts_manifest["variations"]:
            self.assertEqual(v["approval_status"], "PENDING_REVIEW")
            self.assertFalse(v["public_publish_authorized"])
            self.assertTrue((self.root / v["thumbnail_path"]).is_file())
            if has_ffmpeg:
                mp4_file = self.root / v["video_path"]
                self.assertTrue(mp4_file.is_file())
                self.assertIn(b"ftyp", mp4_file.read_bytes()[:16])

        if has_ffmpeg:
            self.assertIn("master_video", artifacts)
            master_mp4 = self.root / artifacts["master_video"]
            self.assertTrue(master_mp4.is_file())
            self.assertIn(b"ftyp", master_mp4.read_bytes()[:16])

        # Verify scene-hash caching on repeat Shorts Autopilot invocation
        proj = self.orch.projects.get_project(run["project_id"])
        outputs_dir = self.root / proj.workspace_path / "outputs"
        timeline = json.loads((self.root / artifacts["shared_timeline"]).read_text(encoding="utf-8"))
        second_pack = self.orch.director.shorts_autopilot.generate_shorts_pack(
            root_dir=self.root,
            outputs_dir=outputs_dir,
            project_id=proj.project_id,
            title=run["request_text"][:64],
            objective=run["request_text"],
            scenes=timeline["tracks"]["scenes"],
            soundtrack_wav=self.root / artifacts["soundtrack_wav"],
            count=3,
        )
        if has_ffmpeg:
            self.assertTrue(
                all(v["render_status"].get("reused_cached_render") is True for v in second_pack["variations"])
            )

    def test_interrupted_production_checkpoint_modify_and_resume(self) -> None:
        partial = self.orch.director.produce(
            "Explain distributed consensus for developers",
            interrupt_after_stage="visual_specifications",
        )
        self.assertEqual(partial["status"], "INTERRUPTED")
        self.assertEqual(len(partial["stages_completed"]), 6)

        modified = self.orch.director.modify_stage(
            partial["run_id"],
            "visual_specifications",
            {"reviewer_note": "Approved cutaway geometry"},
        )
        self.assertEqual(modified["stage_states"]["visual_specifications"]["reviewer_note"], "Approved cutaway geometry")

        resumed = self.orch.director.resume_run(partial["run_id"])
        self.assertEqual(resumed["status"], "COMPLETED")
        self.assertEqual(len(resumed["stages_completed"]), 14)

    def test_quality_center_backup_before_repair_and_mandatory_retest(self) -> None:
        run = self.orch.director.produce("Explain solar microgrids cleanly")
        pid = run["project_id"]
        proj = self.orch.projects.get_project(pid)
        outputs_dir = self.root / proj.workspace_path / "outputs"

        # Break gltf + master wav intentionally
        (outputs_dir / "03_studio_scene.gltf").write_text("{corrupt json", encoding="utf-8")
        (outputs_dir / "06_soundtrack_master.wav").unlink()

        pre_audit = self.orch.quality_center.audit_system_and_projects(project_id=pid)
        self.assertFalse(pre_audit["passed"])

        repair = self.orch.quality_center.repair_project_with_backup(pid)
        self.assertTrue((self.root / repair["backup_path"]).is_dir())
        self.assertFalse(repair["pre_repair_passed"])
        self.assertGreaterEqual(len(repair["repairs_applied"]), 2)
        self.assertTrue(repair["retest_passed"])

        # Re-read repaired artifacts on disk
        gltf_doc = json.loads((outputs_dir / "03_studio_scene.gltf").read_text(encoding="utf-8"))
        self.assertEqual(gltf_doc["asset"]["version"], "2.0")
        self.assertTrue((outputs_dir / "06_soundtrack_master.wav").is_file())


if __name__ == "__main__":
    unittest.main()
