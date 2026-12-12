"""Unit tests for security, SQLite persistence, TaskManager, AgentRegistry, and ECHO."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[2]
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from communication.message_models import MessageStatus, MessageType
from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from core.permissions import (
    SecurityViolationError,
    resolve_confined_path,
    run_allowlisted_command,
    validate_identifier,
)
from core.task_manager import TaskStatus, TaskValidationError


class TestCoreFoundation(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = load_config(root_override=self.root)
        self.orchestrator = ZeroOrchestrator(self.config)
        self.orchestrator.initialize_studio()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_ten_agents_registered_and_persisted(self) -> None:
        records = self.orchestrator.agents.list_records()
        ids = {r["agent_id"] for r in records}
        expected = {
            "ZERO",
            "ECHO",
            "NOVA",
            "ATLAS",
            "PIXEL",
            "MOTION",
            "VOX",
            "EDITOR",
            "SENTINEL",
            "PUBLISHER",
        }
        self.assertEqual(ids, expected)
        self.assertTrue(all(r["behavior_state"] == "IDLE" for r in records))

    def test_security_path_traversal_and_allowlist(self) -> None:
        with self.assertRaises(SecurityViolationError):
            resolve_confined_path(self.root, "../../etc/passwd")
        with self.assertRaises(SecurityViolationError):
            validate_identifier("../bad", "project_id")
        with self.assertRaises(SecurityViolationError):
            run_allowlisted_command(["rm", "-rf", "/"], cwd=self.root)

    def test_task_cannot_complete_without_real_output_file(self) -> None:
        proj = self.orchestrator.projects.create_project("Validation Check")
        task = self.orchestrator.tasks.create_task(
            project_id=proj.project_id,
            assigned_agent="NOVA",
            description="Verify non-simulated output",
            initial_status=TaskStatus.ASSIGNED,
        )
        self.orchestrator.tasks.transition(task.task_id, TaskStatus.RUNNING)
        with self.assertRaises(TaskValidationError):
            self.orchestrator.tasks.transition(task.task_id, TaskStatus.COMPLETED, output_files=[])

        with self.assertRaises(TaskValidationError):
            self.orchestrator.tasks.transition(
                task.task_id,
                TaskStatus.COMPLETED,
                output_files=["projects/does_not_exist.md"],
            )

        out_file = self.root / proj.workspace_path / "outputs" / "verified.txt"
        out_file.write_text("verified output", encoding="utf-8")
        rel = str(out_file.relative_to(self.root))
        completed = self.orchestrator.tasks.transition(
            task.task_id,
            TaskStatus.COMPLETED,
            output_files=[rel],
        )
        self.assertEqual(completed.status, TaskStatus.COMPLETED)
        self.assertIsNotNone(completed.completed_at)

    def test_echo_deduplication_and_delivery(self) -> None:
        m1 = self.orchestrator.echo.send(
            sender="NOVA",
            receiver="ATLAS",
            content="Research package ready.",
            message_type=MessageType.TASK_HANDOFF,
            idempotency_key="unique-handoff-1",
        )
        m2 = self.orchestrator.echo.send(
            sender="NOVA",
            receiver="ATLAS",
            content="Research package ready.",
            message_type=MessageType.TASK_HANDOFF,
            idempotency_key="unique-handoff-1",
        )
        self.assertEqual(m1.message_id, m2.message_id)
        self.assertEqual(m1.status, MessageStatus.DELIVERED)
        atlas = self.orchestrator.agents.get("ATLAS")
        self.assertTrue(any(msg.message_id == m1.message_id for msg in atlas.inbox))


if __name__ == "__main__":
    unittest.main()
