"""Integration tests for agents, ToolRegistry authorization, ECHO correlation IDs, resumability, and CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from tests.unit.test_v030_dual_ollama import _MockOllamaState, _free_port, _make_handler


class TestV030OllamaAgentsEchoIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)
        (self.root / "projects").mkdir(parents=True, exist_ok=True)
        (self.root / "output").mkdir(parents=True, exist_ok=True)
        (self.root / "logs").mkdir(parents=True, exist_ok=True)
        (self.root / "assets" / "models").mkdir(parents=True, exist_ok=True)

        self.state = _MockOllamaState(required_token="int-secret-token-42")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(self.state))
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        self.config = load_config(self.root)
        self.orchestrator = ZeroOrchestrator(self.config)
        self.orchestrator.initialize_studio()
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            base_url=f"http://127.0.0.1:{self.port}",
            token="int-secret-token-42",
            default_model="qwen2.5:3b",
            embedding_model="nomic-embed-text:latest",
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp_dir.cleanup()

    def test_agent_think_routes_tool_calls_safely_and_blocks_unauthorized_tools(self) -> None:
        nova = self.orchestrator.agents.get("NOVA")
        ctx = self.orchestrator._build_agent_context()
        res = nova.think(
            "TRIGGER_TOOL_READ inspect workspace",
            ctx,
            enable_tool_calls=True,
        )
        self.assertTrue(res["llm_used"])
        self.assertEqual(len(res["tool_executions"]), 2)
        # First authorized tool succeeds; second unauthorized/unknown tool is blocked cleanly
        self.assertTrue(res["tool_executions"][0]["ok"])
        self.assertEqual(res["tool_executions"][0]["tool"], "workspace_list_files")
        self.assertFalse(res["tool_executions"][1]["ok"])
        self.assertEqual(res["tool_executions"][1]["tool"], "forbidden_shell_exec")

    def test_all_ten_agents_and_resumable_echo_collaboration_with_correlation_ids(self) -> None:
        project, _ = self.orchestrator.create_production_project(
            "Dual Ollama Verification",
            "Verify multi-agent collaboration with Remote Ollama",
        )

        # Simulate interrupted collaboration: fail at SENTINEL by pointing remote to closed port mid-run?
        # Even cleaner: test clean full collaboration with correlation IDs first, then test partial + resume!
        full = self.orchestrator.collaborate_project(project.project_id)
        self.assertTrue(full["ok"])
        self.assertEqual(full["status"], "COMPLETED")
        self.assertEqual(len(full["agent_notes"]), 5)
        self.assertEqual(len(full["handoffs"]), 4)
        collab_id = full["collab_id"]

        history = self.orchestrator.echo.history.list_messages(project_id=project.project_id, limit=50)
        correlated = [m for m in history if m.correlation_id == collab_id]
        self.assertGreaterEqual(len(correlated), 9)

        # Test failure notification & resumable checkpointing
        closed_port = _free_port()
        partial_proj, _ = self.orchestrator.create_production_project(
            "Resumable Collaboration",
            "Recover cleanly after provider interruption",
        )
        # Pre-seed NOVA & ATLAS stage checkpoints for COL-RESUME01 as if interrupted before PIXEL
        resume_id = "COL-RESUME01"
        self.orchestrator.project_memory.set(
            partial_proj.project_id,
            "collab_nova_research",
            {"collab_id": resume_id, "agent_id": "NOVA", "model_id": "qwen2.5:3b", "output": "Saved NOVA output"},
        )
        self.orchestrator.project_memory.set(
            partial_proj.project_id,
            "collab_atlas_plan",
            {"collab_id": resume_id, "agent_id": "ATLAS", "model_id": "qwen2.5:3b", "output": "Saved ATLAS output"},
        )

        # Point to closed port -> PIXEL stage fails cleanly and notifies ZERO via ECHO
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            base_url=f"http://127.0.0.1:{closed_port}",
        )
        interrupted = self.orchestrator.collaborate_project(partial_proj.project_id, resume_collab_id=resume_id)
        self.assertFalse(interrupted["ok"])
        self.assertEqual(interrupted["status"], "AI_UNAVAILABLE")
        self.assertEqual(interrupted["agent_notes"][0]["resumed"], True)
        self.assertEqual(interrupted["agent_notes"][1]["resumed"], True)
        self.assertEqual(interrupted["agent_notes"][2]["agent_id"], "PIXEL")
        self.assertFalse(interrupted["agent_notes"][2]["llm_used"])

        # Restore reachable mock endpoint and resume same collab_id -> finishes COMPLETED
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            base_url=f"http://127.0.0.1:{self.port}",
        )
        resumed = self.orchestrator.collaborate_project(partial_proj.project_id, resume_collab_id=resume_id)
        self.assertTrue(resumed["ok"])
        self.assertEqual(resumed["status"], "COMPLETED")
        self.assertEqual(len(resumed["agent_notes"]), 5)

    def test_v030_cli_commands_end_to_end(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        cli_entry = repo_root / "cli" / "main.py"
        env = {
            **os.environ,
            "ZERO_HOME": str(self.root),
            "ZERO_OLLAMA_REMOTE_TOKEN": "int-secret-token-42",
        }

        def run_cli(*args: str) -> tuple[int, str, str]:
            proc = subprocess.run(
                [sys.executable, str(cli_entry), *args],
                cwd=str(repo_root),
                env=env,
                capture_output=True,
                text=True,
                shell=False,
                check=False,
            )
            return proc.returncode, proc.stdout, proc.stderr

        rc, out, _ = run_cli("--json", "ai", "providers")
        self.assertEqual(rc, 0)
        self.assertIn("ollama", out)

        rc, out, _ = run_cli(
            "--json",
            "ollama",
            "remote",
            "configure",
            "--url",
            f"http://127.0.0.1:{self.port}",
            "--model",
            "qwen2.5:3b",
            "--token-env",
            "ZERO_OLLAMA_REMOTE_TOKEN",
        )
        self.assertEqual(rc, 0)
        self.assertNotIn("int-secret-token-42", out)

        for cmd in (
            ["--json", "ollama", "status"],
            ["--json", "ollama", "local", "status"],
            ["--json", "ollama", "remote", "status"],
            ["--json", "ollama", "models"],
            ["--json", "ollama", "running"],
            ["--json", "ollama", "inspect", "qwen2.5:3b"],
            ["--json", "ollama", "test", "qwen2.5:3b"],
            ["--json", "ollama", "chat", "qwen2.5:3b", "Hello ZERO"],
            ["--json", "ollama", "embeddings", "nomic-embed-text:latest", "Semantic check", "--store-key", "cli_note"],
        ):
            rc, out, err = run_cli(*cmd)
            self.assertEqual(rc, 0, f"Command {cmd} failed: {out}\n{err}")
            self.assertNotIn("int-secret-token-42", out)

        # Pull without --yes must cancel cleanly
        rc, out, _ = run_cli("--json", "ollama", "pull", "llama3.2:3b")
        self.assertNotEqual(rc, 0)
        self.assertTrue(json.loads(out)["cancelled"])


if __name__ == "__main__":
    unittest.main()
