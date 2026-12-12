"""Integration tests for ZERO orchestrator + ECHO handoffs + agent execution."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[2]
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from core.task_manager import TaskStatus


class TestZeroEchoPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = load_config(root_override=self.root)
        self.orchestrator = ZeroOrchestrator(self.config)
        self.orchestrator.initialize_studio()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_full_multi_agent_production_pipeline(self) -> None:
        project, planned_tasks = self.orchestrator.create_production_project(
            title="AI Education",
            objective="Create a Hebrew educational video about artificial intelligence",
        )
        self.assertEqual(len(planned_tasks), 9)

        summary = self.orchestrator.run_project(project.project_id)
        self.assertEqual(summary["project"]["status"], "COMPLETED")
        self.assertEqual(summary["total_tasks"], 9)

        tasks = self.orchestrator.tasks.list_tasks(project_id=project.project_id)
        self.assertTrue(all(t.status == TaskStatus.COMPLETED for t in tasks))
        for task in tasks:
            for rel_out in task.output_files:
                artifact = self.root / rel_out
                self.assertTrue(artifact.is_file(), f"Missing artifact: {rel_out}")
                self.assertGreater(artifact.stat().st_size, 0)

        # Verify SENTINEL QA report & PUBLISHER approval lock
        qa_path = self.root / project.workspace_path / "outputs" / "07_qa_report.json"
        qa_data = json.loads(qa_path.read_text(encoding="utf-8"))
        self.assertTrue(qa_data["passed"])
        self.assertEqual(qa_data["defects"], [])

        pub_path = self.root / project.workspace_path / "outputs" / "08_distribution_package.json"
        pub_data = json.loads(pub_path.read_text(encoding="utf-8"))
        self.assertFalse(pub_data["public_publish_authorized"])

        # Verify ECHO recorded handoffs and work summaries
        messages = self.orchestrator.echo.history.list_messages(project_id=project.project_id, limit=100)
        handoffs = [m for m in messages if m.message_type.value == "task_handoff"]
        self.assertGreaterEqual(len(handoffs), 7)

        # Verify persistent project memory survives fresh orchestrator instance
        reloaded = ZeroOrchestrator(self.config)
        mem = reloaded.project_memory.list_all(project.project_id)
        self.assertIn("qa_report_path", mem)
        self.assertIn("subtitles_srt_path", mem)


if __name__ == "__main__":
    unittest.main()
