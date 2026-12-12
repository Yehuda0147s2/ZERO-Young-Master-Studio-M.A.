"""Integration tests for ZERO v0.4.0 Full Studio CLI and end-to-end media production."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parent.parent.parent


def _run_cli(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(STUDIO_ROOT / "cli" / "main.py"), *args],
        cwd=str(STUDIO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        shell=False,
        check=False,
    )


class TestFullStudioIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)
        self.env = {**os.environ, "ZERO_HOME": str(self.root)}
        init_res = _run_cli(["--json", "init"], self.env)
        self.assertEqual(init_res.returncode, 0, init_res.stderr)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_world_status_and_export_gltf(self) -> None:
        status_res = _run_cli(["--json", "world", "status"], self.env)
        self.assertEqual(status_res.returncode, 0, status_res.stderr)
        status_data = json.loads(status_res.stdout)
        self.assertEqual(len(status_data["headquarters_rooms"]), 10)
        self.assertEqual(status_data["permanent_characters"][0]["character_id"], "YOUNG_MASTER")

        export_res = _run_cli(["--json", "world", "export", "--name", "hq_scene"], self.env)
        self.assertEqual(export_res.returncode, 0, export_res.stderr)
        export_data = json.loads(export_res.stdout)
        self.assertTrue(export_data["exported"])
        exported_file = self.root / export_data["path"]
        self.assertTrue(exported_file.is_file())
        parsed_gltf = json.loads(exported_file.read_text(encoding="utf-8"))
        self.assertEqual(parsed_gltf["asset"]["version"], "2.0")

    def test_factory_video_produces_gltf_wav_and_mp4(self) -> None:
        res = _run_cli(["--json", "factory", "video", "Quantum Computing Basics"], self.env)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        pid = data["project"]["project_id"]
        outputs_dir = self.root / "projects" / pid / "outputs"

        self.assertTrue((outputs_dir / "03_studio_scene.gltf").is_file())
        self.assertTrue((outputs_dir / "05_narration_cue.wav").is_file())
        self.assertTrue((outputs_dir / "06_edit_manifest.json").is_file())
        self.assertTrue((outputs_dir / "07_qa_report.json").is_file())

        qa = json.loads((outputs_dir / "07_qa_report.json").read_text(encoding="utf-8"))
        self.assertTrue(qa["passed"], qa)

        if shutil.which("ffmpeg"):
            mp4 = outputs_dir / "06_studio_preview.mp4"
            self.assertTrue(mp4.is_file())
            self.assertIn(b"ftyp", mp4.read_bytes()[:16])


if __name__ == "__main__":
    unittest.main()
