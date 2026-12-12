"""`zero status`, `zero logs`, and `zero config show` commands."""

from __future__ import annotations

import json

from core.config import load_config, read_system_resources
from core.orchestrator import ZeroOrchestrator


def run_status(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    initialized = orchestrator.db.is_initialized()
    if initialized:
        orchestrator.ensure_initialized()
    counts = orchestrator.db.get_counts() if initialized else {}
    echo_status = orchestrator.echo.get_status() if initialized else {"status": "NOT_INITIALIZED"}
    ai_status = orchestrator.models.get_ai_status() if initialized else {"runtime": orchestrator.models.backend.get_runtime_status(), "models_registered": 0, "models_loaded": 0}
    provider_status = orchestrator.providers.get_provider_status(probe_network=False)
    resources = read_system_resources(config.root_dir)

    payload = {
        "studio": config.studio_name,
        "version": config.version,
        "initialized": initialized,
        "offline_only": config.offline_only,
        "db_path": str(config.db_path),
        "counts": counts,
        "echo": echo_status,
        "ai": ai_status,
        "providers": provider_status,
        "resources": resources,
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"{config.studio_name} (v{config.version})")
        print(f"  Initialized : {'YES' if initialized else 'NO (run: zero init)'}")
        print(f"  Offline Mode: {config.offline_only}")
        print(f"  Database    : {config.db_path}")
        if initialized:
            print(
                f"  Counts      : agents={counts['agents']} projects={counts['projects']} "
                f"tasks={counts['tasks']} messages={counts['messages']} logs={counts['system_logs']}"
            )
            print(f"  ECHO Bus    : {echo_status['status']} (total={echo_status['total_messages']})")
            rt = ai_status["runtime"]
            print(
                f"  AI Provider : {provider_status['active_provider']} (endpoint={provider_status['active_endpoint']}) | "
                f"{rt['backend']} (available={rt['available']}, models={ai_status['models_registered']})"
            )
        print(
            f"  Hardware    : {resources['architecture']} | {resources['cpu_cores']} cores | "
            f"RAM avail={resources['ram_available_mb']}MB | Disk free={resources['disk_free_gb']}GB"
        )
    return 0


def run_logs(limit: int = 30, level: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    logs = orchestrator.db.fetch_logs(limit=limit, level=level)
    if as_json:
        print(json.dumps({"logs": logs}, indent=2))
    else:
        if not logs:
            print("No system logs recorded yet.")
        for entry in logs:
            proj = f" [{entry['project_id']}]" if entry.get("project_id") else ""
            print(
                f"{entry['timestamp']} | {entry['level']:<7} | {entry['component']:<9}{proj} | {entry['message']}"
            )
    return 0


def run_config_show(as_json: bool = False) -> int:
    config = load_config()
    safe = config.to_safe_dict()
    if as_json:
        print(json.dumps(safe, indent=2))
    else:
        print("ZERO Safe Configuration:")
        for key, value in safe.items():
            print(f"  {key:<22}: {value}")
    return 0
