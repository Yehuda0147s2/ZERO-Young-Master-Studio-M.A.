"""`zero agents ...` commands."""

from __future__ import annotations

import json

from core.config import load_config
from core.orchestrator import ZeroOrchestrator


def run_agents_list(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    agents = orchestrator.agents.list_records()
    if as_json:
        print(json.dumps({"agents": agents}, indent=2))
    else:
        print(f"Registered Agents ({len(agents)}):")
        for a in agents:
            print(
                f"  {a['agent_id']:<10} | {a['role']:<32} | room={a['workspace_room']}"
            )
    return 0


def run_agents_status(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    agents = orchestrator.agents.list_records()
    if as_json:
        print(json.dumps({"agents": agents}, indent=2))
    else:
        print("Agent Health & Digital-Human Behavior State:")
        for a in agents:
            active = a["active_task_id"] or "-"
            print(
                f"  {a['agent_id']:<10} | health={a['health_status']:<7} | "
                f"behavior={a['behavior_state']:<9} | workload={a['current_workload']} | task={active}"
            )
    return 0


def run_agent_execute(agent_id: str, objective: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    result = orchestrator.run_single_agent(agent_id=agent_id, objective=objective)
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        task = result["task"]
        print(f"[{task['assigned_agent']}] Completed task {task['task_id']} (project {task['project_id']})")
        for out in task["output_files"]:
            print(f"  Output: {out}")
    return 0


def run_agent_execute_task(agent_id: str, task_id: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    task = orchestrator.execute_agent_task(agent_id=agent_id, task_id=task_id)
    if as_json:
        print(json.dumps({"task": task.to_dict()}, indent=2))
    else:
        print(f"[{task.assigned_agent}] Executed task {task.task_id} -> {task.status.value}")
        for out in task.output_files:
            print(f"  Output: {out}")
    return 0


def run_agent_think(
    agent_id: str,
    prompt: str,
    project_id: str | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    result = orchestrator.agent_think(agent_id=agent_id, prompt=prompt, project_id=project_id)
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        print(f"[{result['agent_id']} · {result['role']}] status={result['validation_status']} (llm_used={result['llm_used']})")
        if result["llm_used"]:
            print(result["output"])
        else:
            print(f"  [{result.get('failure_category') or 'UNAVAILABLE'}] {result.get('error')}")
    return 0 if result["llm_used"] else 2


def run_agents_collaborate(
    project_id: str,
    resume_collab_id: str | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    result = orchestrator.collaborate_project(project_id=project_id, resume_collab_id=resume_collab_id)
    if as_json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{result['summary']}")
        for note in result["agent_notes"]:
            if note.get("llm_used"):
                prev = ",".join(note.get("preceding_agents_read") or []) or "none"
                print(f"  {note['agent_id']:<10} (ok | read=[{prev}]) -> {note['response'][:180]}")
            else:
                print(f"  {note['agent_id']:<10} ({note.get('failure_category')}) -> {note.get('error')}")
    return 0 if result.get("ok") else 2
