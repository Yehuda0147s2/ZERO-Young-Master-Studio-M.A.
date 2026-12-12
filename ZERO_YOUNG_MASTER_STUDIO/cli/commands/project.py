"""`zero project ...` commands."""

from __future__ import annotations

import json

from core.config import load_config
from core.orchestrator import ZeroOrchestrator


def run_project_create(title: str, objective: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    project, tasks = orchestrator.create_production_project(title=title, objective=objective)
    payload = {"project": project.to_dict(), "tasks": [t.to_dict() for t in tasks]}
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Created project {project.project_id}: {project.title} ({project.status})")
        print(f"  Workspace: {project.workspace_path}")
        print(f"  Planned tasks ({len(tasks)}):")
        for t in tasks:
            print(f"    {t.task_id} | {t.assigned_agent:<9} | {t.status.value:<9} | {t.description}")
    return 0


def run_project_list(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    projects = orchestrator.projects.list_projects()
    if as_json:
        print(json.dumps({"projects": [p.to_dict() for p in projects]}, indent=2))
    else:
        if not projects:
            print("No projects yet. Create one with: zero project create \"AI Education\"")
        for p in projects:
            print(f"  {p.project_id} | {p.status:<10} | {p.title} | {p.workspace_path}")
    return 0


def run_project_show(project_id: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    project = orchestrator.projects.get_project(project_id)
    tasks = orchestrator.tasks.list_tasks(project_id=project_id)
    memory = orchestrator.project_memory.list_all(project_id)
    payload = {
        "project": project.to_dict(),
        "tasks": [t.to_dict() for t in tasks],
        "memory": memory,
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Project {project.project_id}: {project.title} [{project.status}]")
        print(f"  Objective: {project.objective}")
        print(f"  Workspace: {project.workspace_path}")
        for t in tasks:
            print(f"  - {t.task_id} [{t.assigned_agent}] {t.status.value} -> outputs={t.output_files}")
    return 0


def run_project_run(project_id: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    result = orchestrator.run_project(project_id=project_id)
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        proj = result["project"]
        print(
            f"Project {proj['project_id']} finished with status={proj['status']} "
            f"({result['total_tasks']} tasks verified)."
        )
    return 0
