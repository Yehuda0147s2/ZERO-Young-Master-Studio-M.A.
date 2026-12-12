"""`zero doctor` diagnostic command."""

from __future__ import annotations

import json
import shutil
import sys

from core.config import load_config, read_system_resources
from core.orchestrator import ZeroOrchestrator


def run_doctor(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    if orchestrator.db.is_initialized():
        orchestrator.ensure_initialized()
    resources = read_system_resources(config.root_dir)

    ai_runtime = orchestrator.models.backend.get_runtime_status()
    provider_status = orchestrator.providers.get_provider_status(probe_network=True)
    ollama_caps = provider_status["capabilities"]
    tools = {
        "python3": sys.version.split()[0],
        "git": shutil.which("git") or "not found",
        "ollama_bin": ollama_caps.get("local_ollama_binary") or "not installed (experimental on Android)",
        "ollama_remote": (
            provider_status["providers"]["ollama_remote"]["base_url"]
            if provider_status["providers"]["ollama_remote"]["available"]
            else ("configured (unreachable)" if ollama_caps.get("remote_ollama_configured") else "not configured")
        ),
        "llama.cpp": ai_runtime["mode"] if ai_runtime["available"] else "not installed (optional local GGUF inference)",
        "pytest": shutil.which("pytest") or "not installed (use python3 -m unittest)",
        "ruff": shutil.which("ruff") or "not installed",
        "mypy": shutil.which("mypy") or "not installed",
        "ffmpeg": shutil.which("ffmpeg") or "not installed (needed Phase 5)",
        "blender": shutil.which("blender") or "not installed (needed Phase 4 desktop)",
    }
    checks = [
        {
            "name": "python_version",
            "ok": sys.version_info >= (3, 11),
            "detail": sys.version.split()[0],
        },
        {
            "name": "database_initialized",
            "ok": orchestrator.db.is_initialized(),
            "detail": str(config.db_path),
        },
        {
            "name": "agents_registered",
            "ok": (orchestrator.db.get_counts().get("agents", 0) == 10)
            if orchestrator.db.is_initialized()
            else False,
            "detail": f"{orchestrator.db.get_counts().get('agents', 0) if orchestrator.db.is_initialized() else 0}/10",
        },
        {
            "name": "specialist_agents_registered",
            "ok": len(orchestrator.specialists.list_records()) == 15
            if orchestrator.db.is_initialized()
            else False,
            "detail": f"{len(orchestrator.specialists.list_records()) if orchestrator.db.is_initialized() else 0}/15",
        },
        {
            "name": "writable_workspace",
            "ok": config.root_dir.exists() and config.root_dir.is_dir(),
            "detail": str(config.root_dir),
        },
    ]
    android_termux = orchestrator.models.get_android_termux_compatibility()
    payload = {
        "healthy": all(c["ok"] for c in checks),
        "checks": checks,
        "tools": tools,
        "providers": provider_status,
        "resources": resources,
        "android_termux": android_termux,
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print("ZERO Doctor Diagnostics:")
        for c in checks:
            mark = "OK" if c["ok"] else "WARN"
            print(f"  [{mark}] {c['name']}: {c['detail']}")
        print("  Tooling Availability:")
        for name, val in tools.items():
            print(f"    {name:<10}: {val}")
        print(
            f"  Android/Termux: is_termux={android_termux['running_on_termux']} | "
            f"host_arch={android_termux['host_architecture']} | target={android_termux['target_android_architecture']}"
        )
    return 0 if payload["healthy"] else 1
