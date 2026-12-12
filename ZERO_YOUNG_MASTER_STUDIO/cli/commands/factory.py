"""`zero factory ...` commands delegating to NOVA and ZERO orchestrator."""

from __future__ import annotations

import json

from core.config import load_config
from core.orchestrator import ZeroOrchestrator


def run_factory_research(topic: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    result = orchestrator.run_single_agent("NOVA", objective=topic)
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        task = result["task"]
        print(f"NOVA Research Completed for: {topic}")
        print(f"  Project: {task['project_id']} | Task: {task['task_id']}")
        for path in task["output_files"]:
            print(f"  Artifact: {path}")
    return 0


def run_factory_video(topic: str, as_json: bool = False) -> int:
    """Create and execute a full multi-agent pre-production & manifest pipeline."""
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    project, _ = orchestrator.create_production_project(title=topic, objective=topic)
    result = orchestrator.run_project(project.project_id)
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        print(
            f"ZERO FACTORY pipeline completed for '{topic}' "
            f"(Project {project.project_id}, {result['total_tasks']} tasks verified)."
        )
        print(f"  Artifacts directory: {project.workspace_path}/outputs")
    return 0
