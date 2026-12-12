"""Unit tests for ZERO v0.3.0 Dual Ollama & Multi-Provider architecture (mock HTTP server)."""

from __future__ import annotations

import json
import os
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from integrations.llm.types import InferenceRequest
from integrations.providers.config import redact_dict, redact_secret, validate_ollama_url


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _MockOllamaState:
    def __init__(self, required_token: str | None = None) -> None:
        self.required_token = required_token
        self.version = "0.5.12-mock"
        self.legacy_embed_only = False
        self.pull_calls = 0
        self.unload_calls: list[str] = []
        self.chat_requests: list[dict] = []
        self.delay_seconds = 0.0
        self.stream_chunks = ["{\"agent\":", "\"NOVA\",", "\"summary\":", "\"ok\"}"]


def _make_handler(state: _MockOllamaState):
    class MockOllamaHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return

        def _check_auth(self) -> bool:
            if not state.required_token:
                return True
            auth = self.headers.get("Authorization", "")
            if auth != f"Bearer {state.required_token}":
                self._send_json(401, {"error": "unauthorized token"})
                return False
            return True

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def _send_json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if not self._check_auth():
                return
            if self.path == "/api/version":
                self._send_json(200, {"version": state.version})
            elif self.path == "/api/tags":
                self._send_json(
                    200,
                    {
                        "models": [
                            {
                                "name": "qwen2.5:3b",
                                "size": 1900000000,
                                "details": {"parameter_size": "3B", "quantization_level": "Q4_K_M"},
                            },
                            {
                                "name": "nomic-embed-text:latest",
                                "size": 274000000,
                                "details": {"parameter_size": "137M", "quantization_level": "F16"},
                            },
                        ]
                    },
                )
            elif self.path == "/api/ps":
                self._send_json(
                    200,
                    {
                        "models": [
                            {"name": "qwen2.5:3b", "size_vram": 1800000000, "expires_at": "2026-12-31T00:00:00Z"}
                        ]
                    },
                )
            else:
                self._send_json(404, {"error": f"unknown path {self.path}"})

        def do_POST(self) -> None:
            if not self._check_auth():
                return
            if state.delay_seconds > 0:
                threading.Event().wait(state.delay_seconds)
            body = self._read_json()

            if self.path == "/api/show":
                model = body.get("model", "")
                if model == "missing-model":
                    self._send_json(404, {"error": f"model '{model}' not found"})
                    return
                self._send_json(
                    200,
                    {
                        "details": {"family": "qwen2", "parameter_size": "3B", "quantization_level": "Q4_K_M"},
                        "capabilities": ["completion", "tools"],
                    },
                )
                return

            if self.path == "/api/generate":
                if body.get("keep_alive") == 0:
                    state.unload_calls.append(str(body.get("model", "")))
                    self._send_json(200, {"done": True, "done_reason": "unload"})
                    return
                model = body.get("model", "")
                if model == "missing-model":
                    self._send_json(404, {"error": f"model '{model}' not found"})
                    return
                self._send_json(
                    200,
                    {
                        "model": model,
                        "response": f"Generated answer for: {body.get('prompt', '')[:40]}",
                        "done": True,
                        "eval_count": 12,
                        "prompt_eval_count": 8,
                    },
                )
                return

            if self.path == "/api/chat":
                state.chat_requests.append(body)
                model = body.get("model", "")
                if model == "missing-model":
                    self._send_json(404, {"error": f"model '{model}' not found"})
                    return

                if body.get("stream"):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-ndjson")
                    self.end_headers()
                    for idx, chunk in enumerate(state.stream_chunks):
                        is_last = idx == len(state.stream_chunks) - 1
                        line = json.dumps(
                            {
                                "model": model,
                                "message": {"role": "assistant", "content": chunk},
                                "done": False,
                            }
                        ).encode("utf-8") + b"\n"
                        self.wfile.write(line)
                        self.wfile.flush()
                        if state.delay_seconds > 0 and not is_last:
                            threading.Event().wait(state.delay_seconds)
                    done_line = json.dumps(
                        {"model": model, "message": {"role": "assistant", "content": ""}, "done": True, "eval_count": 9}
                    ).encode("utf-8") + b"\n"
                    self.wfile.write(done_line)
                    self.wfile.flush()
                    return

                user_msgs = [m.get("content", "") for m in body.get("messages", []) if m.get("role") == "user"]
                last_prompt = str(user_msgs[-1] if user_msgs else "")
                if "TRIGGER_TOOL_READ" in last_prompt and "Tool Execution Results:" not in last_prompt:
                    self._send_json(
                        200,
                        {
                            "model": model,
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [
                                    {"function": {"name": "workspace_list_files", "arguments": {"relative_dir": "cli"}}},
                                    {"function": {"name": "forbidden_shell_exec", "arguments": {"cmd": "id"}}},
                                ],
                            },
                            "done": True,
                        },
                    )
                    return

                self._send_json(
                    200,
                    {
                        "model": model,
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(
                                {
                                    "agent": "NOVA",
                                    "role": "AI Researcher",
                                    "summary": "Mock Ollama structured reply",
                                    "details": last_prompt[:60],
                                    "next_step": "proceed",
                                }
                            ),
                        },
                        "done": True,
                        "eval_count": 24,
                    },
                )
                return

            if self.path == "/api/embed":
                if state.legacy_embed_only:
                    self._send_json(404, {"error": "legacy server"})
                    return
                inp = body.get("input", "")
                texts = inp if isinstance(inp, list) else [str(inp)]
                vectors = [[float(len(t) % 7 + 1), 0.5, 0.25, 0.1] for t in texts]
                self._send_json(200, {"model": body.get("model"), "embeddings": vectors})
                return

            if self.path == "/api/embeddings":
                prompt = str(body.get("prompt", ""))
                self._send_json(200, {"embedding": [float(len(prompt) % 5 + 1), 0.4, 0.2, 0.1]})
                return

            if self.path == "/api/pull":
                state.pull_calls += 1
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.end_headers()
                for ev in [{"status": "pulling manifest"}, {"status": "success"}]:
                    self.wfile.write(json.dumps(ev).encode("utf-8") + b"\n")
                return

            self._send_json(404, {"error": f"unknown endpoint {self.path}"})

    return MockOllamaHandler


class TestV030DualOllama(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)
        (self.root / "projects").mkdir(parents=True, exist_ok=True)
        (self.root / "output").mkdir(parents=True, exist_ok=True)
        (self.root / "logs").mkdir(parents=True, exist_ok=True)
        (self.root / "assets" / "models").mkdir(parents=True, exist_ok=True)

        self.state = _MockOllamaState(required_token="super-secret-remote-token-9876")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(self.state))
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        self.config = load_config(self.root)
        self.orchestrator = ZeroOrchestrator(self.config)
        self.orchestrator.initialize_studio()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp_dir.cleanup()

    def test_url_validation_and_secret_redaction(self) -> None:
        self.assertFalse(validate_ollama_url("file:///etc/passwd", is_remote=True).valid)
        self.assertFalse(validate_ollama_url("http://user:pass@192.168.1.50:11434", is_remote=True).valid)
        self.assertFalse(validate_ollama_url("http://169.254.169.254:11434", is_remote=True).valid)
        self.assertFalse(validate_ollama_url("http://192.168.1.50:11434", is_remote=False).valid)
        self.assertFalse(validate_ollama_url("http://8.8.8.8:11434", is_remote=True, auth_configured=False).valid)

        self.assertTrue(validate_ollama_url("http://127.0.0.1:11434", is_remote=False).valid)
        self.assertTrue(validate_ollama_url("http://192.168.1.50:11434", is_remote=True).valid)
        self.assertTrue(validate_ollama_url("http://100.88.12.4:11434", is_remote=True).valid)
        self.assertTrue(validate_ollama_url("https://8.8.8.8:11434", is_remote=True, auth_configured=True).valid)

        raw = "Authorization: Bearer abcdef123456 at https://alice:hunter2@host.lan"
        redacted = redact_secret(raw, ["abcdef123456"])
        self.assertNotIn("abcdef123456", redacted)
        self.assertNotIn("hunter2", redacted)
        d_redacted = redact_dict({"token": "tok-xyz", "auth_configured": True})
        self.assertEqual(d_redacted["token"], "[REDACTED]")
        self.assertTrue(d_redacted["auth_configured"])

    def test_remote_configuration_secret_isolation_and_auth_failure(self) -> None:
        # Configure URL pointing to mock server (loopback allowed as remote test host when localhost/127.0.0.1)
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            base_url=f"http://127.0.0.1:{self.port}",
            token="wrong-token",
            default_model="qwen2.5:3b",
        )
        # Verify providers.json never contains the secret
        cfg_text = (self.root / "config" / "providers.json").read_text(encoding="utf-8")
        self.assertNotIn("wrong-token", cfg_text)
        # Verify secret file permissions are owner-only (0600)
        secret_file = self.root / ".secrets" / "ollama_remote.json"
        self.assertEqual(oct(secret_file.stat().st_mode & 0o777), "0o600")

        bad_health = self.orchestrator.providers.remote_ollama.health_check()
        self.assertFalse(bad_health.available)
        self.assertEqual(bad_health.failure_category, "auth_failed")

        # Update to valid token
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            token="super-secret-remote-token-9876",
        )
        ok_health = self.orchestrator.providers.remote_ollama.health_check()
        self.assertTrue(ok_health.available)
        self.assertEqual(ok_health.version, "0.5.12-mock")

        # Ensure secret never leaks in provider status output
        status_json = json.dumps(self.orchestrator.providers.get_provider_status(probe_network=True))
        self.assertNotIn("super-secret-remote-token-9876", status_json)

    def test_ollama_api_models_inspect_chat_stream_pull_and_cancel(self) -> None:
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            base_url=f"http://127.0.0.1:{self.port}",
            token="super-secret-remote-token-9876",
            default_model="qwen2.5:3b",
        )
        remote = self.orchestrator.providers.remote_ollama

        tags = remote.list_models()
        self.assertTrue(tags["ok"])
        self.assertEqual(len(tags["models"]), 2)

        ps = remote.list_running_models()
        self.assertTrue(ps["ok"])
        self.assertEqual(ps["models"][0]["name"], "qwen2.5:3b")

        info = remote.inspect_model("qwen2.5:3b")
        self.assertTrue(info["ok"])
        self.assertIn("tools", info["details"]["capabilities"])

        missing = remote.inspect_model("missing-model")
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["failure_category"], "invalid_model")

        gen = remote.generate("qwen2.5:3b", InferenceRequest(prompt="Summarize ZERO"))
        self.assertTrue(gen.ok)
        self.assertIn("Generated answer", gen.text)

        # Streaming NDJSON + structured JSON
        chunks = list(
            remote.stream_chat(
                "qwen2.5:3b",
                [{"role": "user", "content": "Emit JSON"}],
                format_schema="json",
            )
        )
        self.assertTrue(chunks[-1]["done"])
        self.assertTrue(chunks[-1]["ok"])
        self.assertEqual(json.loads(chunks[-1]["text"])["agent"], "NOVA")

        # Streaming cancellation
        self.state.delay_seconds = 0.05
        cancel_ev = threading.Event()
        stream_it = remote.stream_chat("qwen2.5:3b", [{"role": "user", "content": "Cancel test"}])
        first = next(stream_it)
        self.assertTrue(first["ok"])
        cancel_ev.set()
        # Verify pre-cancelled chat request stops immediately
        cancelled_resp = remote.chat(
            "qwen2.5:3b",
            [{"role": "user", "content": "Should cancel"}],
            cancel_event=cancel_ev,
        )
        self.assertFalse(cancelled_resp.ok)
        self.assertEqual(cancelled_resp.failure_category, "cancelled")
        self.state.delay_seconds = 0.0

        # Model pull requires explicit approval
        denied = remote.pull_model("llama3.2:3b", approved=False)
        self.assertFalse(denied["ok"])
        self.assertTrue(denied["cancelled"])
        self.assertEqual(self.state.pull_calls, 0)

        approved = remote.pull_model("llama3.2:3b", approved=True)
        self.assertTrue(approved["ok"])
        self.assertEqual(self.state.pull_calls, 1)

    def test_embeddings_semantic_search_and_legacy_fallback(self) -> None:
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            base_url=f"http://127.0.0.1:{self.port}",
            token="super-secret-remote-token-9876",
            embedding_model="nomic-embed-text:latest",
        )
        emb = self.orchestrator.providers.embed_texts(["3D virtual studio scene design", "Audio narration script"])
        self.assertTrue(emb["ok"])
        self.assertEqual(len(emb["embeddings"]), 2)

        self.orchestrator.memory.store_embedding(
            scope="project_memory",
            owner_id="PRJ-1",
            memory_key="scene_note",
            source_text="3D virtual studio scene design",
            model_name="nomic-embed-text:latest",
            provider_name="ollama:remote",
            vector=emb["embeddings"][0],
        )
        self.orchestrator.memory.store_embedding(
            scope="project_memory",
            owner_id="PRJ-1",
            memory_key="audio_note",
            source_text="Audio narration script",
            model_name="nomic-embed-text:latest",
            provider_name="ollama:remote",
            vector=[-1.0, -0.5, -0.25, -0.1],
        )
        hits = self.orchestrator.memory.semantic_search(emb["embeddings"][0], limit=2)
        self.assertEqual(len(hits), 2)
        self.assertEqual(hits[0]["key"], "scene_note")
        self.assertGreater(hits[0]["score"], hits[1]["score"])

        # Legacy /api/embeddings fallback when /api/embed returns 404
        self.state.legacy_embed_only = True
        legacy_res = self.orchestrator.providers.embed_texts(["fallback test"])
        self.assertTrue(legacy_res["ok"])
        self.assertEqual(len(legacy_res["embeddings"][0]), 4)

    def test_rate_limit_timeout_provider_switching_and_explicit_fallback(self) -> None:
        # 1. Rate limiting
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            base_url=f"http://127.0.0.1:{self.port}",
            token="super-secret-remote-token-9876",
            default_model="qwen2.5:3b",
        )
        self.orchestrator.providers.provider_config.ollama.remote.rate_limit_rpm = 2
        self.orchestrator.providers.save_configuration()
        self.assertTrue(self.orchestrator.providers.remote_ollama.health_check().available)
        self.assertTrue(self.orchestrator.providers.remote_ollama.health_check().available)
        limited = self.orchestrator.providers.remote_ollama.health_check()
        self.assertFalse(limited.available)
        self.assertEqual(limited.failure_category, "rate_limited")

        # Restore normal rate limit & test timeout
        self.orchestrator.providers.provider_config.ollama.remote.rate_limit_rpm = 100
        self.orchestrator.providers.save_configuration()
        self.state.delay_seconds = 1.5
        timed_out = self.orchestrator.providers.remote_ollama.chat(
            "qwen2.5:3b",
            [{"role": "user", "content": "slow prompt"}],
            timeout_seconds=1,
        )
        self.assertFalse(timed_out.ok)
        self.assertEqual(timed_out.failure_category, "timeout")
        self.state.delay_seconds = 0.0

        # 2. Explicit fallback policy: point remote to closed port, local to mock server
        closed_port = _free_port()
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="local",
            base_url=f"http://127.0.0.1:{self.port}",
            default_model="qwen2.5:3b",
        )
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            base_url=f"http://127.0.0.1:{closed_port}",
            default_model="qwen2.5:3b",
            fallback_enabled=False,
        )
        # Fallback disabled -> MUST NOT silently fall back to local
        no_fb = self.orchestrator.providers.infer_for_agent("NOVA", InferenceRequest(prompt="hello"))
        self.assertFalse(no_fb.ok)
        self.assertEqual(no_fb.failure_category, "unreachable")

        # Fallback explicitly enabled -> switches to local (local Ollama does not carry remote Bearer auth)
        self.state.required_token = None
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            fallback_enabled=True,
            fallback_endpoint="local",
        )
        with_fb = self.orchestrator.providers.infer_for_agent("NOVA", InferenceRequest(prompt="hello"))
        self.assertTrue(with_fb.ok)
        self.assertEqual(with_fb.backend, "ollama:local")

        # Switching active provider to llama.cpp preserves llama.cpp independence
        switched = self.orchestrator.providers.set_provider("llama.cpp")
        self.assertEqual(switched["active_provider"], "llama.cpp")

    def test_tls_verification_failure_when_self_signed(self) -> None:
        openssl = shutil.which("openssl")
        if not openssl:
            self.skipTest("openssl not available for self-signed TLS server test")
        cert = self.root / "cert.pem"
        key = self.root / "key.pem"
        subprocess.run(
            [
                openssl,
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-keyout",
                str(key),
                "-out",
                str(cert),
                "-days",
                "1",
                "-nodes",
                "-subj",
                "/CN=127.0.0.1",
            ],
            check=True,
            capture_output=True,
        )
        tls_server = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(self.state))
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=str(cert), keyfile=str(key))
        tls_server.socket = ctx.wrap_socket(tls_server.socket, server_side=True)
        tls_port = tls_server.server_address[1]
        t = threading.Thread(target=tls_server.serve_forever, daemon=True)
        t.start()
        try:
            self.orchestrator.providers.configure_ollama_endpoint(
                mode="remote",
                base_url=f"https://127.0.0.1:{tls_port}",
                token="super-secret-remote-token-9876",
                verify_tls=True,
            )
            rep = self.orchestrator.providers.remote_ollama.health_check()
            self.assertFalse(rep.available)
            self.assertEqual(rep.failure_category, "tls_error")
        finally:
            tls_server.shutdown()
            tls_server.server_close()

    def test_real_local_ollama_probe_is_honest_when_not_running(self) -> None:
        # Test against an unused local port to ensure no fabricated local availability
        unused_port = _free_port()
        self.orchestrator.providers.configure_ollama_endpoint(
            mode="local",
            base_url=f"http://127.0.0.1:{unused_port}",
        )
        report = self.orchestrator.providers.local_ollama.health_check(timeout_seconds=1)
        self.assertFalse(report.available)
        self.assertTrue(report.experimental)
        self.assertEqual(report.failure_category, "unreachable")


if __name__ == "__main__":
    unittest.main()
