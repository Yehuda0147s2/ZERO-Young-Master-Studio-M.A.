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



def run_factory_styles(as_json: bool = False) -> int:
    """List deterministic FFmpeg looks available in the local video studio."""
    from factory.video_studio import list_style_profiles

    styles = list_style_profiles()
    if as_json:
        print(json.dumps({"styles": styles, "renderer": "FFmpeg", "generative": False}, indent=2))
    else:
        print("ZERO Video Studio — deterministic FFmpeg looks")
        for item in styles:
            print(f"  {item['style']}: {item['description']}")
        print("Note: these are color/edit treatments, not generative style transfer.")
    return 0


def run_factory_remake(
    source: str,
    *,
    style: str = "cinematic",
    output: str | None = None,
    crf: int = 20,
    as_json: bool = False,
) -> int:
    """Render a new styled derivative from a user-supplied local video."""
    from pathlib import Path

    from core.config import load_config
    from factory.video_studio import render_style_variant

    config = load_config()
    source_path = Path(source).expanduser()
    output_path = Path(output) if output else Path(f"{source_path.stem}_{style}.mp4")
    result = render_style_variant(
        source_path=source_path,
        output_path=output_path,
        style=style,
        cwd=config.root_dir,
        crf=crf,
    )
    if as_json:
        print(json.dumps(result, indent=2))
    elif result.get("rendered"):
        print(f"Video style variant rendered: {result['output']}")
        print(f"Manifest: {result['manifest']}")
        print("Approval: PENDING_REVIEW (publishing is not authorized).")
    else:
        print(f"Video render unavailable: {result.get('reason')} — {result.get('detail', '')}")
    return 0 if result.get("rendered") else 1
