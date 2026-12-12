"""End-to-end CLI system tests executing the real `zero` entrypoint."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[2]
CLI_MAIN = STUDIO_ROOT / "cli" / "main.py"


class TestCliEndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.env = os.environ.copy()
        self.env["ZERO_HOME"] = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_zero(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI_MAIN), *args],
            cwd=str(STUDIO_ROOT),
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_cli_workflow_init_create_run_status(self) -> None:
        r_init = self._run_zero("--json", "init")
        self.assertEqual(r_init.returncode, 0, r_init.stderr)
        init_data = json.loads(r_init.stdout)
        self.assertEqual(init_data["agents_registered"], 10)

        r_create = self._run_zero("--json", "project", "create", "Hebrew AI Lesson")
        self.assertEqual(r_create.returncode, 0, r_create.stderr)
        proj_id = json.loads(r_create.stdout)["project"]["project_id"]

        r_run = self._run_zero("--json", "project", "run", proj_id)
        self.assertEqual(r_run.returncode, 0, r_run.stderr)
        run_data = json.loads(r_run.stdout)
        self.assertEqual(run_data["project"]["status"], "COMPLETED")

        r_echo = self._run_zero("--json", "echo", "history", "--project", proj_id)
        self.assertEqual(r_echo.returncode, 0, r_echo.stderr)
        echo_data = json.loads(r_echo.stdout)
        self.assertGreater(len(echo_data["messages"]), 5)

        r_doc = self._run_zero("--json", "doctor")
        self.assertEqual(r_doc.returncode, 0, r_doc.stderr)
        self.assertTrue(json.loads(r_doc.stdout)["healthy"])

        r_evo = self._run_zero("--json", "evolution", "inspect")
        self.assertEqual(r_evo.returncode, 0, r_evo.stderr)
        self.assertEqual(json.loads(r_evo.stdout)["syntax_errors"], [])


if __name__ == "__main__":
    unittest.main()
