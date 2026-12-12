"""Pure-Python 3D Virtual Studio HQ layout and glTF 2.0 scene exporter."""

from __future__ import annotations

import base64
import json
import math
import struct
from typing import Any

YOUNG_MASTER_CHARACTER_SPEC: dict[str, Any] = {
    "character_id": "YOUNG_MASTER",
    "role": "Permanent Studio Educator",
    "age": 28,
    "hair": "Short black curly hair",
    "eyewear": "Glasses",
    "facial_hair": "Goatee",
    "wardrobe": {
        "jacket": "Blue and gold jacket",
        "shirt": "Black shirt",
        "trousers": "Dark trousers",
        "footwear": "Sneakers",
    },
    "continuity_locked": True,
    "phase_4_runtime": "GLB/GLTF + Three.js",
}

STUDIO_ROOM_SPECS: tuple[dict[str, Any], ...] = (
    {"agent_id": "ZERO", "room": "ZERO Command Center", "angle_deg": 0, "color_hex": "#F59E0B", "wing": "Command"},
    {"agent_id": "ECHO", "room": "ECHO Communication Center", "angle_deg": 36, "color_hex": "#38BDF8", "wing": "Comms"},
    {"agent_id": "NOVA", "room": "NOVA Research Lab", "angle_deg": 72, "color_hex": "#818CF8", "wing": "Research"},
    {"agent_id": "PIXEL", "room": "PIXEL Creative Studio", "angle_deg": 108, "color_hex": "#F472B6", "wing": "Design"},
    {"agent_id": "ATLAS", "room": "ATLAS Architecture Studio", "angle_deg": 144, "color_hex": "#34D399", "wing": "3D World"},
    {"agent_id": "MOTION", "room": "MOTION Animation Stage", "angle_deg": 180, "color_hex": "#FB923C", "wing": "Motion"},
    {"agent_id": "VOX", "room": "VOX Audio Studio", "angle_deg": 216, "color_hex": "#A78BFA", "wing": "Audio"},
    {"agent_id": "EDITOR", "room": "EDITOR Production Room", "angle_deg": 252, "color_hex": "#2DD4BF", "wing": "Editorial"},
    {"agent_id": "SENTINEL", "room": "SENTINEL Quality Lab", "angle_deg": 288, "color_hex": "#F87171", "wing": "QA"},
    {"agent_id": "PUBLISHER", "room": "PUBLISHER Distribution Center", "angle_deg": 324, "color_hex": "#60A5FA", "wing": "Distribution"},
)


def compute_room_layout(
    agents: list[dict[str, Any]] | None = None,
    ring_radius: float = 9.5,
) -> list[dict[str, Any]]:
    """Compute deterministic 3D spatial coordinates for all 10 studio rooms."""
    by_id = {str(a.get("agent_id", "")).upper(): a for a in (agents or [])}
    layout: list[dict[str, Any]] = []
    for spec in STUDIO_ROOM_SPECS:
        aid = str(spec["agent_id"])
        rad = math.radians(float(spec["angle_deg"]))
        x = round(math.sin(rad) * ring_radius, 3)
        z = round(-math.cos(rad) * ring_radius, 3)
        agent_row = by_id.get(aid, {})
        layout.append(
            {
                "agent_id": aid,
                "room": str(agent_row.get("workspace_room") or spec["room"]),
                "wing": spec["wing"],
                "behavior_state": str(agent_row.get("behavior_state") or "IDLE"),
                "health_status": str(agent_row.get("health_status") or "HEALTHY"),
                "current_workload": int(agent_row.get("current_workload") or 0),
                "angle_deg": spec["angle_deg"],
                "color_hex": spec["color_hex"],
                "position": [x, 0.0, z],
                "facing_yaw_rad": round(math.atan2(-x, -z), 4),
            }
        )
    return layout


def _hex_to_rgba(hex_color: str, alpha: float = 1.0) -> list[float]:
    clean = hex_color.lstrip("#")
    r = int(clean[0:2], 16) / 255.0
    g = int(clean[2:4], 16) / 255.0
    b = int(clean[4:6], 16) / 255.0
    return [round(r, 4), round(g, 4), round(b, 4), alpha]


def _box_mesh_data(hx: float, hy: float, hz: float) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]], list[int]]:
    """Return vertices, normals, and triangle indices for an axis-aligned box centered at origin."""
    faces = [
        # +Z front
        (((-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)), (0.0, 0.0, 1.0)),
        # -Z back
        (((hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)), (0.0, 0.0, -1.0)),
        # +X right
        (((hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)), (1.0, 0.0, 0.0)),
        # -X left
        (((-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)), (-1.0, 0.0, 0.0)),
        # +Y top
        (((-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)), (0.0, 1.0, 0.0)),
        # -Y bottom
        (((-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)), (0.0, -1.0, 0.0)),
    ]
    positions: list[tuple[float, float, float]] = []
    normals: list[tuple[float, float, float]] = []
    indices: list[int] = []
    for verts, normal in faces:
        base = len(positions)
        positions.extend(verts)
        normals.extend([normal] * 4)
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    return positions, normals, indices


def build_studio_gltf(
    title: str,
    objective: str,
    agents: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a valid glTF 2.0 JSON document with embedded base64 binary buffer."""
    binary_chunks = bytearray()
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    meshes: list[dict[str, Any]] = []
    materials: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []

    def add_material(name: str, hex_color: str, metallic: float = 0.25, roughness: float = 0.45) -> int:
        idx = len(materials)
        materials.append(
            {
                "name": name,
                "pbrMetallicRoughness": {
                    "baseColorFactor": _hex_to_rgba(hex_color),
                    "metallicFactor": metallic,
                    "roughnessFactor": roughness,
                },
            }
        )
        return idx

    def add_box_mesh(name: str, sx: float, sy: float, sz: float, material_idx: int) -> int:
        pos, norm, ind = _box_mesh_data(sx * 0.5, sy * 0.5, sz * 0.5)

        def append_bytes(raw: bytes, target: int) -> tuple[int, int]:
            while len(binary_chunks) % 4 != 0:
                binary_chunks.append(0)
            offset = len(binary_chunks)
            binary_chunks.extend(raw)
            bv_idx = len(buffer_views)
            buffer_views.append(
                {
                    "buffer": 0,
                    "byteOffset": offset,
                    "byteLength": len(raw),
                    "target": target,
                }
            )
            return bv_idx, len(raw)

        pos_raw = b"".join(struct.pack("<3f", *v) for v in pos)
        norm_raw = b"".join(struct.pack("<3f", *n) for n in norm)
        ind_raw = b"".join(struct.pack("<H", i) for i in ind)

        bv_pos, _ = append_bytes(pos_raw, 34962)
        bv_norm, _ = append_bytes(norm_raw, 34962)
        bv_ind, _ = append_bytes(ind_raw, 34963)

        min_xyz = [round(min(v[i] for v in pos), 6) for i in range(3)]
        max_xyz = [round(max(v[i] for v in pos), 6) for i in range(3)]

        acc_pos = len(accessors)
        accessors.append(
            {
                "bufferView": bv_pos,
                "componentType": 5126,
                "count": len(pos),
                "type": "VEC3",
                "min": min_xyz,
                "max": max_xyz,
            }
        )
        acc_norm = len(accessors)
        accessors.append(
            {
                "bufferView": bv_norm,
                "componentType": 5126,
                "count": len(norm),
                "type": "VEC3",
            }
        )
        acc_ind = len(accessors)
        accessors.append(
            {
                "bufferView": bv_ind,
                "componentType": 5123,
                "count": len(ind),
                "type": "SCALAR",
            }
        )

        mesh_idx = len(meshes)
        meshes.append(
            {
                "name": name,
                "primitives": [
                    {
                        "attributes": {"POSITION": acc_pos, "NORMAL": acc_norm},
                        "indices": acc_ind,
                        "material": material_idx,
                    }
                ],
            }
        )
        return mesh_idx

    mat_floor = add_material("StudioFloor", "#1E293B", metallic=0.1, roughness=0.7)
    mat_stage = add_material("CentralStage", "#334155", metallic=0.35, roughness=0.35)
    mat_gold = add_material("GoldTrim", "#D4A017", metallic=0.85, roughness=0.25)
    mat_blue_jacket = add_material("YoungMasterJacket", "#1D4ED8", metallic=0.1, roughness=0.55)
    mat_black_cloth = add_material("BlackShirtTrousers", "#111827", metallic=0.05, roughness=0.8)
    mat_skin = add_material("YoungMasterSkin", "#D49A73", metallic=0.0, roughness=0.65)
    mat_desk = add_material("AgentWorkstation", "#0F172A", metallic=0.4, roughness=0.4)

    mesh_floor = add_box_mesh("StudioFloorDeck", 28.0, 0.2, 28.0, mat_floor)
    mesh_stage = add_box_mesh("YoungMasterPodium", 4.4, 0.35, 4.4, mat_stage)
    mesh_ring_trim = add_box_mesh("PodiumGoldTrim", 4.5, 0.08, 4.5, mat_gold)
    mesh_ym_legs = add_box_mesh("YoungMasterTrousers", 0.42, 0.85, 0.24, mat_black_cloth)
    mesh_ym_torso = add_box_mesh("YoungMasterJacket", 0.54, 0.68, 0.28, mat_blue_jacket)
    mesh_ym_head = add_box_mesh("YoungMasterHead", 0.28, 0.3, 0.28, mat_skin)
    mesh_ym_hair = add_box_mesh("YoungMasterCurlyHair", 0.31, 0.14, 0.31, mat_black_cloth)
    mesh_desk = add_box_mesh("StationDesk", 2.2, 0.78, 1.1, mat_desk)

    def add_node(
        name: str,
        *,
        mesh: int | None = None,
        translation: list[float] | None = None,
        children: list[int] | None = None,
        extras: dict[str, Any] | None = None,
    ) -> int:
        idx = len(nodes)
        node: dict[str, Any] = {"name": name}
        if mesh is not None:
            node["mesh"] = mesh
        if translation is not None:
            node["translation"] = translation
        if children:
            node["children"] = children
        if extras:
            node["extras"] = extras
        nodes.append(node)
        return idx

    floor_node = add_node("ZERO_Studio_Floor", mesh=mesh_floor, translation=[0.0, -0.1, 0.0])
    stage_node = add_node("YoungMaster_Stage_Podium", mesh=mesh_stage, translation=[0.0, 0.175, 0.0])
    trim_node = add_node("YoungMaster_Stage_GoldTrim", mesh=mesh_ring_trim, translation=[0.0, 0.36, 0.0])

    ym_legs_node = add_node("YOUNG_MASTER_Trousers", mesh=mesh_ym_legs, translation=[0.0, 0.425, 0.0])
    ym_torso_node = add_node("YOUNG_MASTER_BlueGoldJacket", mesh=mesh_ym_torso, translation=[0.0, 1.18, 0.0])
    ym_head_node = add_node("YOUNG_MASTER_HeadGlassesGoatee", mesh=mesh_ym_head, translation=[0.0, 1.69, 0.0])
    ym_hair_node = add_node("YOUNG_MASTER_CurlyBlackHair", mesh=mesh_ym_hair, translation=[0.0, 1.88, 0.0])
    ym_root = add_node(
        "YOUNG_MASTER",
        translation=[0.0, 0.36, 0.0],
        children=[ym_legs_node, ym_torso_node, ym_head_node, ym_hair_node],
        extras=YOUNG_MASTER_CHARACTER_SPEC,
    )

    rooms = compute_room_layout(agents)
    root_children = [floor_node, stage_node, trim_node, ym_root]
    for room in rooms:
        mat_beacon = add_material(f"RoomBeacon_{room['agent_id']}", str(room["color_hex"]), metallic=0.3, roughness=0.35)
        mesh_beacon = add_box_mesh(f"StationBeacon_{room['agent_id']}", 0.55, 1.35, 0.35, mat_beacon)
        x, _, z = room["position"]
        desk_node = add_node(f"StationDesk_{room['agent_id']}", mesh=mesh_desk, translation=[0.0, 0.39, 0.0])
        avatar_node = add_node(f"AgentAvatar_{room['agent_id']}", mesh=mesh_beacon, translation=[0.0, 0.675, -0.75])
        room_node = add_node(
            str(room["room"]),
            translation=[x, 0.0, z],
            children=[desk_node, avatar_node],
            extras={
                "agent_id": room["agent_id"],
                "behavior_state": room["behavior_state"],
                "wing": room["wing"],
            },
        )
        root_children.append(room_node)

    hq_root = add_node(
        "ZERO_VIRTUAL_STUDIO_HQ",
        children=root_children,
        extras={"title": title, "objective": objective, "room_count": len(rooms)},
    )

    encoded_buf = base64.b64encode(bytes(binary_chunks)).decode("ascii")
    gltf_doc: dict[str, Any] = {
        "asset": {
            "version": "2.0",
            "generator": "ZERO — YOUNG MASTER STUDIO Phase-4 glTF Builder",
            "copyright": "Open-Source Studio Scene",
        },
        "scene": 0,
        "scenes": [{"name": "ZERO_HQ_Scene", "nodes": [hq_root]}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [
            {
                "byteLength": len(binary_chunks),
                "uri": f"data:application/octet-stream;base64,{encoded_buf}",
            }
        ],
    }

    stats = {
        "gltf_version": "2.0",
        "nodes_count": len(nodes),
        "meshes_count": len(meshes),
        "materials_count": len(materials),
        "buffer_bytes": len(binary_chunks),
        "rooms_count": len(rooms),
    }
    return gltf_doc, stats
