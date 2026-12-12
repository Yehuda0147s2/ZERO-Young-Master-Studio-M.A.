"""Unit tests for Phase 3 local AI engine, GGUF parser, ResourceManager, ToolRegistry, and MemoryManager."""

from __future__ import annotations

import os
import struct
import sys
import tempfile
import time
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[2]
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from core.permissions import SecurityViolationError
from core.tool_registry import PermissionLevel, ToolDefinition, ToolExecutionError
from integrations.llm.gguf_inspector import GgufFormatError, estimate_ram_mb, inspect_gguf_file
from integrations.llm.types import InferenceRequest


def write_minimal_gguf(path: Path, arch: str = "llama", ctx_len: int = 4096, model_name: str = "TinyTest") -> Path:
    """Create a valid GGUF v3 binary header file for parser and registry tests."""
    kv_entries: list[tuple[str, int, bytes]] = []

    def _str_bytes(text: str) -> bytes:
        raw = text.encode("utf-8")
        return struct.pack("<Q", len(raw)) + raw

    # general.architecture (type 8 = string)
    kv_entries.append(("general.architecture", 8, _str_bytes(arch)))
    # general.name (type 8 = string)
    kv_entries.append(("general.name", 8, _str_bytes(model_name)))
    # <arch>.context_length (type 4 = uint32)
    kv_entries.append((f"{arch}.context_length", 4, struct.pack("<I", ctx_len)))

    with path.open("wb") as fp:
        fp.write(b"GGUF")
        fp.write(struct.pack("<I", 3))  # GGUF v3
        fp.write(struct.pack("<Q", 0))  # tensor count
        fp.write(struct.pack("<Q", len(kv_entries)))
        for key, vtype, val_bytes in kv_entries:
            fp.write(_str_bytes(key))
            fp.write(struct.pack("<I", vtype))
            fp.write(val_bytes)
        fp.write(b"\x00" * 128)
    return path


class TestPhase3Intelligence(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = load_config(root_override=self.root)
        self.orchestrator = ZeroOrchestrator(self.config)
        self.orchestrator.initialize_studio()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_gguf_inspector_and_model_registry(self) -> None:
        models_dir = self.root / "assets" / "models"
        gguf_path = write_minimal_gguf(models_dir / "qwen-test-q4_k_m.gguf", arch="qwen2", ctx_len=8192, model_name="QwenTest")
        info = inspect_gguf_file(gguf_path)
        self.assertEqual(info["format"], "gguf")
        self.assertEqual(info["gguf_version"], 3)
        self.assertEqual(info["architecture"], "qwen2")
        self.assertEqual(info["quantization"], "Q4_K_M")
        self.assertEqual(info["context_length"], 8192)
        self.assertGreaterEqual(info["estimated_ram_mb"], estimate_ram_mb(info["file_size_bytes"], 8192))

        discovered = self.orchestrator.models.registry.discover_local_gguf()
        self.assertEqual(len(discovered), 1)

        rec = self.orchestrator.models.registry.register_model(gguf_path, name="test-qwen")
        self.assertEqual(rec.name, "test-qwen")
        self.assertEqual(rec.health_status, "VALIDATED")
        self.assertFalse(rec.loaded)

        # Invalid GGUF magic must fail cleanly
        bad_file = models_dir / "corrupt.gguf"
        bad_file.write_bytes(b"NOPE" + b"\x00" * 32)
        with self.assertRaises(GgufFormatError):
            inspect_gguf_file(bad_file)

    def test_single_model_loading_and_low_memory_recovery(self) -> None:
        models_dir = self.root / "assets" / "models"
        m1 = write_minimal_gguf(models_dir / "model-a-q4_k_m.gguf", model_name="ModelA")
        m2 = write_minimal_gguf(models_dir / "model-b-q4_k_m.gguf", model_name="ModelB")

        r1 = self.orchestrator.models.registry.register_model(m1, name="model-a")
        r2 = self.orchestrator.models.registry.register_model(m2, name="model-b")

        load1 = self.orchestrator.models.load_model(r1.model_id)
        self.assertTrue(load1["model"]["loaded"])

        # Single-model mode automatically unloads model-a when loading model-b
        load2 = self.orchestrator.models.load_model(r2.model_id)
        self.assertTrue(load2["model"]["loaded"])
        self.assertIn(r1.model_id, load2["unloaded_previous"])
        self.assertFalse(self.orchestrator.models.registry.get_model(r1.model_id).loaded)

        # Exceeding RAM cap must raise MemoryError cleanly
        with self.orchestrator.db.connect() as conn:
            conn.execute("UPDATE models SET estimated_ram_mb = 999999 WHERE model_id = ?", (r1.model_id,))
        with self.assertRaises(MemoryError):
            self.orchestrator.models.load_model(r1.model_id)

        # Populate conversation turns and run low-memory recovery
        for idx in range(15):
            self.orchestrator.memory.append_turn(
                session_id="sess-trim",
                agent_id="NOVA",
                role="user",
                content=f"turn {idx}",
            )
        recovery = self.orchestrator.models.resources.recover_low_memory(keep_turns=5)
        self.assertIn(r2.model_id, recovery["unloaded_models"])
        self.assertEqual(recovery["trimmed_conversation_turns"], 10)
        self.assertFalse(self.orchestrator.models.registry.get_model(r2.model_id).loaded)

    def test_validation_failure_categories_and_harness_inference(self) -> None:
        models_dir = self.root / "assets" / "models"
        gguf = write_minimal_gguf(models_dir / "local-q4_k_m.gguf")
        rec = self.orchestrator.models.registry.register_model(gguf, name="local-q4")

        bad_arch_gguf = write_minimal_gguf(
            models_dir / "weird-arch-q4_k_m.gguf",
            arch="proprietary_xyz",
            model_name="WeirdModel",
        )
        bad_arch_rec = self.orchestrator.models.registry.register_model(bad_arch_gguf, name="weird-arch")

        prev_bin = os.environ.get("ZERO_LLAMA_BIN")
        os.environ["ZERO_LLAMA_BIN"] = ""
        try:
            # 1. Missing executable cleanly returns missing_executable
            clean_cfg = load_config(root_override=self.root)
            clean_orch = ZeroOrchestrator(clean_cfg)
            status = clean_orch.models.get_ai_status()
            self.assertIn("android_termux", status)
            self.assertIn("hardware_acceleration", status["runtime"])
            self.assertFalse(status["android_termux"]["conservative_profile"]["autoload_large_models"])
            if not status["runtime"]["available"]:
                test_resp = clean_orch.models.test_model(rec.model_id)
                self.assertFalse(test_resp.ok)
                self.assertTrue(test_resp.unavailable)
                self.assertEqual(test_resp.failure_category, "missing_executable")

            # 2. Incompatible architecture returns incompatible_architecture
            arch_resp = clean_orch.models.test_model(bad_arch_rec.model_id)
            self.assertFalse(arch_resp.ok)
            self.assertEqual(arch_resp.failure_category, "incompatible_architecture")

            # 3. Invalid / deleted GGUF file returns invalid_gguf_file
            bad_file = models_dir / "missing-after-reg.gguf"
            write_minimal_gguf(bad_file)
            missing_rec = clean_orch.models.registry.register_model(bad_file, name="vanishing-gguf")
            bad_file.unlink()
            missing_resp = clean_orch.models.test_model(missing_rec.model_id)
            self.assertFalse(missing_resp.ok)
            self.assertEqual(missing_resp.failure_category, "invalid_gguf_file")

            # 4. Controlled harness binary tests version check, genuine_inference_ok, and RAM telemetry
            ok_script = self.root / "fake_llama_cli.py"
            ok_script.write_text(
                "#!/usr/bin/env python3\n"
                "import sys\n"
                "if '--version' in sys.argv:\n"
                "    print('version: llama-harness-b4000')\n"
                "    sys.exit(0)\n"
                "print('{\"status\": \"ok\", \"source\": \"harness\"}')\n",
                encoding="utf-8",
            )
            ok_script.chmod(0o755)
            os.environ["ZERO_LLAMA_BIN"] = str(ok_script)
            cfg_with_bin = load_config(root_override=self.root)
            orch_with_bin = ZeroOrchestrator(cfg_with_bin)
            rt = orch_with_bin.models.backend.get_runtime_status()
            self.assertTrue(rt["available"])
            self.assertIn("llama-harness-b4000", rt["runtime_version"])

            resp = orch_with_bin.models.test_model(rec.model_id)
            self.assertTrue(resp.ok)
            self.assertEqual(resp.validation_status, "genuine_inference_ok")
            self.assertIn('"status": "ok"', resp.text)
            self.assertIn("ram_available_before_mb", resp.ram_usage)

            # 5. Model loading failure returns model_loading_failed
            fail_load_script = self.root / "fail_load_llama_cli.py"
            fail_load_script.write_text(
                "#!/usr/bin/env python3\n"
                "import sys\n"
                "if '--version' in sys.argv:\n"
                "    print('version: llama-harness-b4000')\n"
                "    sys.exit(0)\n"
                "sys.stderr.write('llama_model_load: error loading model tensors\\n')\n"
                "sys.exit(1)\n",
                encoding="utf-8",
            )
            fail_load_script.chmod(0o755)
            os.environ["ZERO_LLAMA_BIN"] = str(fail_load_script)
            orch_fail = ZeroOrchestrator(load_config(root_override=self.root))
            fail_resp = orch_fail.models.test_model(rec.model_id)
            self.assertFalse(fail_resp.ok)
            self.assertEqual(fail_resp.failure_category, "model_loading_failed")

            # 6. Insufficient RAM returns insufficient_ram
            with orch_with_bin.db.connect() as conn:
                conn.execute("UPDATE models SET estimated_ram_mb = 999999 WHERE model_id = ?", (rec.model_id,))
            ram_resp = orch_with_bin.models.test_model(rec.model_id)
            self.assertFalse(ram_resp.ok)
            self.assertEqual(ram_resp.failure_category, "insufficient_ram")
            with orch_with_bin.db.connect() as conn:
                conn.execute("UPDATE models SET estimated_ram_mb = 256 WHERE model_id = ?", (rec.model_id,))

            # 7. Timeout script triggers inference_timeout cleanly
            slow_script = self.root / "slow_llama_cli.py"
            slow_script.write_text(
                "#!/usr/bin/env python3\n"
                "import sys, time\n"
                "if '--version' in sys.argv:\n"
                "    print('version: llama-harness-b4000')\n"
                "    sys.exit(0)\n"
                "time.sleep(3)\n",
                encoding="utf-8",
            )
            slow_script.chmod(0o755)
            os.environ["ZERO_LLAMA_BIN"] = str(slow_script)
            orch_slow = ZeroOrchestrator(load_config(root_override=self.root))
            timeout_resp = orch_slow.models.infer_for_agent(
                "NOVA",
                InferenceRequest(prompt="Test timeout", timeout_seconds=1, model_id=rec.model_id),
            )
            self.assertFalse(timeout_resp.ok)
            self.assertEqual(timeout_resp.failure_category, "inference_timeout")
            self.assertEqual(orch_slow.models.registry.get_model(rec.model_id).health_status, "ERROR")
        finally:
            if prev_bin is None:
                os.environ.pop("ZERO_LLAMA_BIN", None)
            else:
                os.environ["ZERO_LLAMA_BIN"] = prev_bin

    def test_tool_registry_permissions_schema_path_and_timeout(self) -> None:
        tools = {t["name"]: t for t in self.orchestrator.tools.list_tools()}
        self.assertIn("workspace_list_files", tools)
        self.assertIn("workspace_read_file", tools)
        self.assertIn("workspace_write_artifact", tools)
        self.assertIn("memory_search", tools)
        self.assertIn("ast_inspect_module", tools)
        self.assertIn("echo_send_message", tools)

        # Read-only agent cannot execute workspace_write_artifact
        with self.assertRaises(SecurityViolationError):
            self.orchestrator.tools.execute(
                tool_name="workspace_write_artifact",
                agent_id="OBSERVER",
                agent_permissions=["read_only"],
                payload={"project_id": "PRJ-1", "filename": "out.txt", "content": "x"},
            )

        # Missing required schema field raises ToolExecutionError
        with self.assertRaises(ToolExecutionError):
            self.orchestrator.tools.execute(
                tool_name="workspace_read_file",
                agent_id="NOVA",
                agent_permissions=["write_project_outputs"],
                payload={},
            )

        # Path traversal attempt inside tool fails and records FAILED audit entry
        with self.assertRaises(ToolExecutionError):
            self.orchestrator.tools.execute(
                tool_name="workspace_read_file",
                agent_id="NOVA",
                agent_permissions=["write_project_outputs"],
                payload={"relative_path": "../../etc/passwd"},
            )

        # Timeout enforcement logs TIMEOUT
        self.orchestrator.tools.register(
            ToolDefinition(
                name="slow_test_tool",
                description="Tool that sleeps past timeout",
                input_schema={"wait": "integer"},
                output_schema={},
                permission_level=PermissionLevel.READ_ONLY,
                timeout_seconds=1,
                handler=lambda args: (time.sleep(float(args["wait"])), {"done": True})[1],
            )
        )
        with self.assertRaises(ToolExecutionError):
            self.orchestrator.tools.execute(
                tool_name="slow_test_tool",
                agent_id="ZERO",
                agent_permissions=["assign_tasks"],
                payload={"wait": 2},
            )

        with self.orchestrator.db.connect() as conn:
            statuses = [
                r["status"]
                for r in conn.execute("SELECT status FROM tool_executions ORDER BY executed_at ASC").fetchall()
            ]
        self.assertIn("FAILED", statuses)
        self.assertIn("TIMEOUT", statuses)

    def test_memory_manager_context_limits_and_search(self) -> None:
        for i in range(6):
            self.orchestrator.memory.append_turn(
                session_id="sess-ctx",
                agent_id="VOX",
                role="user" if i % 2 == 0 else "assistant",
                content=f"Hebrew educational narration segment {i} " + ("x" * 180),
                project_id="PRJ-MEMTEST",
            )
        bounded = self.orchestrator.memory.get_recent_context("sess-ctx", max_tokens=150, max_turns=10)
        self.assertGreaterEqual(len(bounded), 1)
        self.assertLess(len(bounded), 6)
        self.assertLessEqual(sum(t["token_estimate"] for t in bounded), 150)

        self.orchestrator.agent_memory.set("NOVA", "topic", {"subject": "Quantum Computing"})
        results = self.orchestrator.memory.search("Quantum")
        self.assertTrue(any(m["scope"] == "agent_memory" for m in results["matches"]))

        conv_results = self.orchestrator.memory.search("narration")
        self.assertTrue(any(m["scope"] == "conversation_memory" for m in conv_results["matches"]))


if __name__ == "__main__":
    unittest.main()
