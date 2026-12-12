"""`zero init` command implementation."""

from __future__ import annotations

import json
from typing import Any

from core.config import load_config
from core.logging_setup import configure_logging
from core.orchestrator import ZeroOrchestrator


def run_init(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    configure_logging(config.logs_dir, config.log_level, orchestrator.db)
    result = orchestrator.initialize_studio()
    payload: dict[str, Any] = {
        "command": "zero init",
        "studio": config.studio_name,
        "version": config.version,
        **result,
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"[ZERO] Initialized {config.studio_name} v{config.version}")
        print(f"  Database: {result['db_path']}")
        print(f"  Migrations applied: {result['applied_migrations'] or 'none (already current)'}")
        print(f"  Agents registered: {result['agents_registered']}/10")
    return 0
