"""`zero world ...` commands (Phase 4 Three.js + glTF 2.0 virtual HQ & Young Master spec)."""

from __future__ import annotations

import json

from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from core.permissions import resolve_confined_path, validate_identifier
from world.studio_scene import (
    YOUNG_MASTER_CHARACTER_SPEC,
    build_studio_gltf,
    compute_room_layout,
)


def run_world_status(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    agents = orchestrator.agents.list_records()
    rooms = compute_room_layout(agents)
    payload = {
        "phase": "Phase 4 Active (Three.js 3D HQ + Pure-Python glTF 2.0 Scene Pipeline)",
        "headquarters_rooms": rooms,
        "permanent_characters": [YOUNG_MASTER_CHARACTER_SPEC],
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print("ZERO WORLD Status (Phase 4 Three.js + glTF 2.0 Virtual HQ Active):")
        for r in rooms:
            pos = r["position"]
            print(
                f"  {r['room']:<30} | agent={r['agent_id']:<10} | state={r['behavior_state']:<9} | "
                f"pos=({pos[0]}, {pos[1]}, {pos[2]})"
            )
    return 0


def run_world_characters(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    agents = orchestrator.agents.list_records()
    rooms_by_agent = {r["agent_id"]: r for r in compute_room_layout(agents)}
    payload = {
        "permanent_lead": YOUNG_MASTER_CHARACTER_SPEC,
        "digital_workforce": [
            {
                "agent_id": a["agent_id"],
                "role": a["role"],
                "room": a["workspace_room"],
                "behavior_state": a["behavior_state"],
                "position": rooms_by_agent.get(a["agent_id"], {}).get("position", [0.0, 0.0, 0.0]),
                "color_hex": rooms_by_agent.get(a["agent_id"], {}).get("color_hex", "#F59E0B"),
            }
            for a in agents
        ],
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        ym = YOUNG_MASTER_CHARACTER_SPEC
        print(
            f"Permanent Lead: {ym['character_id']} (Age {ym['age']}, {ym['hair']}, "
            f"{ym['eyewear']}, {ym['facial_hair']}, {ym['wardrobe']['jacket']})"
        )
        print("Registered Digital Workforce Avatars (10):")
        for a in agents:
            print(f"  {a['agent_id']:<10} | {a['behavior_state']:<9} | {a['workspace_room']}")
    return 0


def run_world_export(output_name: str = "studio_hq.gltf", as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    safe_stem = validate_identifier(output_name.removesuffix(".gltf"), label="output_name")
    filename = f"{safe_stem}.gltf"

    config.output_dir.mkdir(parents=True, exist_ok=True)
    target = resolve_confined_path(config.output_dir, filename)
    agents = orchestrator.agents.list_records()
    gltf_doc, stats = build_studio_gltf(
        title="ZERO — YOUNG MASTER STUDIO HQ",
        objective="Autonomous Multi-Agent Virtual Studio Headquarters",
        agents=agents,
    )
    target.write_text(json.dumps(gltf_doc, indent=2) + "\n", encoding="utf-8")
    rel_path = str(target.relative_to(config.root_dir))
    payload = {
        "exported": True,
        "path": rel_path,
        "stats": stats,
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Exported glTF 2.0 Virtual Studio HQ -> {rel_path} ({stats['nodes_count']} nodes, {stats['buffer_bytes']} bytes)")
    return 0
