"""Integration tests for 10 intelligent agents, chained ECHO collaboration, tool auth, and Phase 3/v0.2.1 CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[2]
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from core.permissions import SecurityViolationError
from tests.unit.test_phase3_intelligence import write_minimal_gguf


class TestPhase3Collaboration(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = load_config(root_override=self.root)
        self.orchestrator = ZeroOrchestrator(self.config)
        self.orchestrator.initialize_studio()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_all_ten_agents_have_distinct_system_prompts(self) -> None:
        prompts: dict[str, str] = {}
        for agent_id in ("ZERO", "ECHO", "NOVA", "ATLAS", "PIXEL", "MOTION", "VOX", "EDITOR", "SENTINEL", "PUBLISHER"):
            agent = self.orchestrator.agents.get(agent_id)
            prompt = agent.load_system_prompt()
            self.assertTrue(len(prompt) > 40, f"Prompt missing or too short for {agent_id}")
            self.assertIn(agent_id, prompt)
            prompts[agent_id] = prompt
        self.assertEqual(len(set(prompts.values())), 10)

    def test_genuine_runtime_and_model_availability_probe(self) -> None:
        """Probe the real host environment honestly without fake harnesses or models."""
        prev = os.environ.pop("ZERO_LLAMA_BIN", None)
        try:
            real_cfg = load_config(root_override=self.root)
            real_orch = ZeroOrchestrator(real_cfg)
            status = real_orch.models.get_ai_status()
            if not status["runtime"]["available"]:
                think_res = real_orch.agent_think("NOVA", "Research capabilities of ZERO")
                self.assertFalse(think_res["llm_used"])
                self.assertTrue(think_res["unavailable"])
                self.assertEqual(think_res["output"], "")
        finally:
            if prev is not None:
                os.environ["ZERO_LLAMA_BIN"] = prev

    def test_echo_collaboration_honest_failure_without_llm_and_chained_handoffs_with_harness(self) -> None:
        project, tasks = self.orchestrator.create_production_project(
            "AI Collaboration Run",
            objective="Explain transformer architectures locally",
        )
        # Verify task assignment ownership enforcement
        first_task = tasks[0]
        completed = self.orchestrator.execute_agent_task(first_task.assigned_agent, first_task.task_id)
        self.assertEqual(completed.status.value, "COMPLETED")

        # Part A: Without an AI runtime or model, collaboration must NOT fake success or substitute synthetic outputs
        prev = os.environ.pop("ZERO_LLAMA_BIN", None)
        try:
            unavail_orch = ZeroOrchestrator(load_config(root_override=self.root))
            if not unavail_orch.models.backend.get_runtime_status()["available"]:
                unavail_collab = unavail_orch.collaborate_project(project.project_id)
                self.assertFalse(unavail_collab["ok"])
                self.assertFalse(unavail_collab["llm_used"])
                self.assertIn(unavail_collab["status"], ("AI_UNAVAILABLE", "FAILED"))

                # Part B: Wire isolated test harness binary + registered GGUF to verify chained NOVA->ATLAS->PIXEL->SENTINEL->ZERO flow
                models_dir = self.root / "assets" / "models"
                gguf_path = write_minimal_gguf(models_dir / "collab-q4_k_m.gguf", model_name="CollabModel")

                harness = self.root / "collab_llama_cli.py"
                harness.write_text(
                    "#!/usr/bin/env python3\n"
                    "import json, sys\n"
                    "if '--version' in sys.argv:\n"
                    "    print('version: llama-harness-b4000')\n"
                    "    sys.exit(0)\n"
                    "prompt = sys.argv[sys.argv.index('-p') + 1]\n"
                    "if 'Agent ID: NOVA' in prompt:\n"
                    "    out = {'agent': 'NOVA', 'role': 'Research Specialist', 'summary': 'NOVA_FINDINGS_TOKEN', 'details': 'Transformers use self-attention', 'next_step': 'ATLAS'}\n"
                    "elif 'Agent ID: ATLAS' in prompt:\n"
                    "    assert 'NOVA_FINDINGS_TOKEN' in prompt, 'ATLAS missing NOVA findings'\n"
                    "    out = {'agent': 'ATLAS', 'role': '3D World Architect', 'summary': 'ATLAS_PLAN_TOKEN', 'details': 'Scene layout from NOVA_FINDINGS_TOKEN', 'next_step': 'PIXEL'}\n"
                    "elif 'Agent ID: PIXEL' in prompt:\n"
                    "    assert 'ATLAS_PLAN_TOKEN' in prompt, 'PIXEL missing ATLAS plan'\n"
                    "    out = {'agent': 'PIXEL', 'role': 'Visual Designer', 'summary': 'PIXEL_DIRECTION_TOKEN', 'details': 'Visual kit matching ATLAS_PLAN_TOKEN', 'next_step': 'SENTINEL'}\n"
                    "elif 'Agent ID: SENTINEL' in prompt:\n"
                    "    assert 'PIXEL_DIRECTION_TOKEN' in prompt, 'SENTINEL missing PIXEL direction'\n"
                    "    out = {'agent': 'SENTINEL', 'role': 'Quality and Verification Specialist', 'summary': 'SENTINEL_QA_TOKEN', 'details': 'Identified 1 latency risk', 'next_step': 'ZERO'}\n"
                    "else:\n"
                    "    assert 'SENTINEL_QA_TOKEN' in prompt, 'ZERO missing SENTINEL review'\n"
                    "    out = {'agent': 'ZERO', 'role': 'Executive Director', 'summary': 'ZERO_FINAL_TOKEN', 'details': 'Consolidated all 4 upstream reports', 'next_step': 'DONE'}\n"
                    "print(json.dumps(out))\n",
                    encoding="utf-8",
                )
                harness.chmod(0o755)
                os.environ["ZERO_LLAMA_BIN"] = str(harness)

                orch = ZeroOrchestrator(load_config(root_override=self.root))
                orch.models.registry.register_model(gguf_path, name="collab-q4")

                # Verify unauthorized tool enforcement on BaseAgent
                ctx = orch._build_agent_context()
                echo_agent = orch.agents.get("ECHO")
                with self.assertRaises(SecurityViolationError):
                    echo_agent.invoke_tool(
                        "workspace_write_artifact",
                        {"project_id": project.project_id, "filename": "x.txt", "content": "nope"},
                        ctx,
                    )

                collab = orch.collaborate_project(project.project_id)
                self.assertTrue(collab["ok"], f"Expected ok collaboration, got: {collab}")
                self.assertEqual(collab["status"], "COMPLETED")
                self.assertEqual(len(collab["agent_notes"]), 5)
                self.assertEqual(len(collab["handoffs"]), 4)
                for note in collab["agent_notes"]:
                    self.assertTrue(note["structured_json_valid"])

                reloaded = ZeroOrchestrator(load_config(root_override=self.root))
                self.assertIsNotNone(reloaded.project_memory.get(project.project_id, "collab_nova_research"))
                self.assertIsNotNone(reloaded.project_memory.get(project.project_id, "collab_zero_consolidation"))
                self.assertIsNotNone(reloaded.agent_memory.get("NOVA", "last_thought"))
                self.assertIsNotNone(reloaded.agent_memory.get("SENTINEL", "last_thought"))

                history = reloaded.echo.history.list_messages(project_id=project.project_id, limit=100)
                msg_types = {m.message_type.value for m in history}
                self.assertIn("agent_request", msg_types)
                self.assertIn("agent_response", msg_types)
                self.assertIn("task_handoff", msg_types)
        finally:
            if prev is None:
                os.environ.pop("ZERO_LLAMA_BIN", None)
            else:
                os.environ["ZERO_LLAMA_BIN"] = prev

    def test_phase3_cli_commands_end_to_end(self) -> None:
        models_dir = self.root / "assets" / "models"
        gguf_path = write_minimal_gguf(models_dir / "cli-test-q4_k_m.gguf", model_name="CliTestModel")

        fake_bin = self.root / "fake_llama_cli.py"
        fake_bin.write_text(
            "#!/usr/bin/env python3\n"
            "import sys\n"
            "if '--version' in sys.argv:\n"
            "    print('version: llama-harness-b4000')\n"
            "    sys.exit(0)\n"
            "args = ' '.join(sys.argv[1:])\n"
            "if 'NOVA' in args:\n"
            "    print('{\"agent\":\"NOVA\",\"role\":\"Research Specialist\",\"summary\":\"Local GGUF verified\",\"details\":\"ok\",\"next_step\":\"ATLAS\"}')\n"
            "else:\n"
            "    print('{\"status\":\"ok\"}')\n",
            encoding="utf-8",
        )
        fake_bin.chmod(0o755)

        env = os.environ.copy()
        env["ZERO_HOME"] = str(self.root)
        env["ZERO_LLAMA_BIN"] = str(fake_bin)
        cli_entry = str(STUDIO_ROOT / "cli" / "main.py")

        def run_cli(*cli_args: str) -> dict:
            proc = subprocess.run(
                [sys.executable, cli_entry, "--json", *cli_args],
                cwd=str(STUDIO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"CLI {cli_args} failed: {proc.stderr} {proc.stdout}")
            return json.loads(proc.stdout)

        ai_status = run_cli("ai", "status")
        self.assertTrue(ai_status["runtime"]["available"])

        reg = run_cli("ai", "models", "register", str(gguf_path), "--name", "cli-q4")
        self.assertEqual(reg["model"]["name"], "cli-q4")

        listed = run_cli("ai", "models", "list")
        self.assertEqual(len(listed["models"]), 1)

        inspected = run_cli("ai", "models", "inspect", "cli-q4")
        self.assertTrue(inspected["health"]["gguf_header_valid"])

        tested = run_cli("ai", "models", "test", "cli-q4")
        self.assertTrue(tested["ok"])
        self.assertEqual(tested["validation_status"], "genuine_inference_ok")

        inferred = run_cli("ai", "infer", "cli-q4", "Explain your role in ZERO")
        self.assertTrue(inferred["ok"])
        self.assertEqual(inferred["validation_status"], "genuine_inference_ok")

        thought = run_cli("agent", "think", "NOVA", "Research artificial intelligence")
        self.assertTrue(thought["llm_used"])
        self.assertTrue(thought["structured_json_valid"])
        self.assertIn("NOVA", thought["output"])

        mem_inspect = run_cli("memory", "inspect")
        self.assertGreaterEqual(mem_inspect["counts"]["conversation_turns"], 2)

        mem_search = run_cli("memory", "search", "artificial")
        self.assertGreaterEqual(len(mem_search["matches"]), 1)

        evo = run_cli("evolution", "inspect")
        self.assertEqual(evo["syntax_errors"], [])
        self.assertGreaterEqual(evo["registered_tools"], 6)


if __name__ == "__main__":
    unittest.main()
