"""`zero memory ...` commands for inspecting and searching local SQLite memory."""

from __future__ import annotations

import json

from core.config import load_config
from core.orchestrator import ZeroOrchestrator


def run_memory_inspect(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    summary = orchestrator.memory.inspect_summary()
    if as_json:
        print(json.dumps(summary, indent=2))
    else:
        c = summary["counts"]
        print("ZERO Memory Summary:")
        print(
            f"  conversation_turns={c['conversation_turns']} | agent_memory={c['agent_memory_entries']} | "
            f"project_memory={c['project_memory_entries']} | tasks={c['task_history_records']} | "
            f"tool_executions={c['tool_executions']}"
        )
        for t in summary["recent_conversation_turns"][:5]:
            print(f"  - [{t['agent_id']}] ({t['role']}) {t['token_estimate']} tok @ {t['created_at']}")
    return 0


def run_memory_search(query: str, limit: int = 20, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    results = orchestrator.memory.search(query=query, limit=limit)
    if as_json:
        print(json.dumps(results, indent=2))
    else:
        print(f"Memory Search '{results['query']}' ({results['count']} matches):")
        for m in results["matches"]:
            print(f"  [{m['scope']}] {m['owner']} :: {m['key']} -> {m['preview']}")
    return 0
