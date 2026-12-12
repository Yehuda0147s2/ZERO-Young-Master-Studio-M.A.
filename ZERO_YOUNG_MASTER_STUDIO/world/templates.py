"""Advanced 3D World Builder — 10 reusable 3D scene templates, procedural props, glTF export, and Visual Asset Inspector."""

from __future__ import annotations

import base64
import json
import math
import struct
import uuid
from pathlib import Path
from typing import Any

from memory.database import Database, utc_now_iso
from world.studio_scene import _box_mesh_data, _hex_to_rgba

SCENE_TEMPLATES: dict[str, dict[str, Any]] = {
    "classroom": {
        "template_id": "classroom",
        "name": "Classroom",
        "category": "Education",
        "backdrop_hex": "#182436",
        "floor_hex": "#273449",
        "accent_hex": "#F59E0B",
        "lighting_preset": {"key_temp": "#fff7ed", "key_intensity": 1.85, "fill_hex": "#93c5fd", "fill_intensity": 0.8},
        "camera_rig": {"position": [8.5, 5.4, 10.5], "target": [0.0, 1.3, 0.0], "fov": 42},
        "props": [
            {"id": "lecture_board", "kind": "board", "size": [5.4, 2.2, 0.14], "pos": [0.0, 2.1, -4.6], "color": "#0F172A"},
            {"id": "podium_desk", "kind": "desk", "size": [1.8, 1.0, 0.9], "pos": [-1.8, 0.5, -1.6], "color": "#78350F"},
            {"id": "desk_row_a", "kind": "desk", "size": [4.2, 0.72, 0.7], "pos": [0.0, 0.36, 2.2], "color": "#475569"},
            {"id": "desk_row_b", "kind": "desk", "size": [4.2, 0.72, 0.7], "pos": [0.0, 0.36, 4.0], "color": "#475569"},
        ],
    },
    "modern_studio": {
        "template_id": "modern_studio",
        "name": "Modern Studio",
        "category": "Broadcast",
        "backdrop_hex": "#0B1220",
        "floor_hex": "#162033",
        "accent_hex": "#38BDF8",
        "lighting_preset": {"key_temp": "#fef3c7", "key_intensity": 1.95, "fill_hex": "#38bdf8", "fill_intensity": 0.9},
        "camera_rig": {"position": [9.0, 5.2, 11.0], "target": [0.0, 1.4, 0.0], "fov": 44},
        "props": [
            {"id": "cyc_wall", "kind": "wall", "size": [9.0, 4.2, 0.2], "pos": [0.0, 2.1, -5.0], "color": "#1E293B"},
            {"id": "presenter_riser", "kind": "stage", "size": [4.4, 0.34, 4.4], "pos": [0.0, 0.17, 0.0], "color": "#334155"},
            {"id": "key_softbox_l", "kind": "light_panel", "size": [0.3, 1.8, 1.2], "pos": [-4.4, 2.6, 1.8], "color": "#E2E8F0"},
            {"id": "key_softbox_r", "kind": "light_panel", "size": [0.3, 1.8, 1.2], "pos": [4.4, 2.6, 1.8], "color": "#E2E8F0"},
        ],
    },
    "science_laboratory": {
        "template_id": "science_laboratory",
        "name": "Science Laboratory",
        "category": "STEM",
        "backdrop_hex": "#0C1821",
        "floor_hex": "#1B2A38",
        "accent_hex": "#2DD4BF",
        "lighting_preset": {"key_temp": "#f0fdfa", "key_intensity": 2.0, "fill_hex": "#2dd4bf", "fill_intensity": 0.75},
        "camera_rig": {"position": [8.8, 5.6, 9.8], "target": [0.0, 1.2, 0.0], "fov": 44},
        "props": [
            {"id": "lab_bench", "kind": "bench", "size": [4.8, 0.9, 1.2], "pos": [0.0, 0.45, -2.5], "color": "#334155"},
            {"id": "containment_hood", "kind": "cabinet", "size": [2.2, 2.6, 1.1], "pos": [-4.2, 1.3, -3.5], "color": "#475569"},
            {"id": "optics_rig", "kind": "instrument", "size": [1.4, 1.4, 1.4], "pos": [3.6, 0.7, -1.6], "color": "#0F766E"},
        ],
    },
    "technology_environment": {
        "template_id": "technology_environment",
        "name": "Technology Environment",
        "category": "Computing",
        "backdrop_hex": "#070D19",
        "floor_hex": "#0F172A",
        "accent_hex": "#818CF8",
        "lighting_preset": {"key_temp": "#eef2ff", "key_intensity": 1.8, "fill_hex": "#818cf8", "fill_intensity": 0.95},
        "camera_rig": {"position": [10.0, 5.8, 10.5], "target": [0.0, 1.4, 0.0], "fov": 45},
        "props": [
            {"id": "server_rack_a", "kind": "rack", "size": [1.0, 2.8, 1.0], "pos": [-4.2, 1.4, -3.6], "color": "#1E293B"},
            {"id": "server_rack_b", "kind": "rack", "size": [1.0, 2.8, 1.0], "pos": [4.2, 1.4, -3.6], "color": "#1E293B"},
            {"id": "holo_table", "kind": "console", "size": [3.2, 0.85, 1.8], "pos": [0.0, 0.425, -2.0], "color": "#312E81"},
        ],
    },
    "city_environment": {
        "template_id": "city_environment",
        "name": "City Environment",
        "category": "Urban",
        "backdrop_hex": "#132238",
        "floor_hex": "#253042",
        "accent_hex": "#FB923C",
        "lighting_preset": {"key_temp": "#fde68a", "key_intensity": 1.9, "fill_hex": "#60a5fa", "fill_intensity": 0.8},
        "camera_rig": {"position": [13.5, 8.0, 13.5], "target": [0.0, 2.2, 0.0], "fov": 46},
        "props": [
            {"id": "tower_west", "kind": "building", "size": [2.6, 6.2, 2.6], "pos": [-5.5, 3.1, -4.5], "color": "#334155"},
            {"id": "tower_east", "kind": "building", "size": [2.8, 7.8, 2.8], "pos": [5.5, 3.9, -4.8], "color": "#475569"},
            {"id": "plaza_stage", "kind": "plaza", "size": [5.2, 0.25, 5.2], "pos": [0.0, 0.125, 0.0], "color": "#64748B"},
        ],
    },
    "museum": {
        "template_id": "museum",
        "name": "Museum",
        "category": "Exhibition",
        "backdrop_hex": "#171717",
        "floor_hex": "#262626",
        "accent_hex": "#D4A017",
        "lighting_preset": {"key_temp": "#fef9c3", "key_intensity": 1.75, "fill_hex": "#a3a3a3", "fill_intensity": 0.65},
        "camera_rig": {"position": [9.0, 5.0, 11.2], "target": [0.0, 1.5, 0.0], "fov": 40},
        "props": [
            {"id": "plinth_left", "kind": "plinth", "size": [1.3, 1.3, 1.3], "pos": [-3.6, 0.65, -2.2], "color": "#404040"},
            {"id": "plinth_right", "kind": "plinth", "size": [1.3, 1.3, 1.3], "pos": [3.6, 0.65, -2.2], "color": "#404040"},
            {"id": "gallery_arch", "kind": "arch", "size": [6.5, 3.6, 0.4], "pos": [0.0, 1.8, -5.2], "color": "#334155"},
        ],
    },
    "space_environment": {
        "template_id": "space_environment",
        "name": "Space Environment",
        "category": "Astronomy",
        "backdrop_hex": "#030712",
        "floor_hex": "#0B1120",
        "accent_hex": "#38BDF8",
        "lighting_preset": {"key_temp": "#f8fafc", "key_intensity": 2.2, "fill_hex": "#1e3a8a", "fill_intensity": 0.7},
        "camera_rig": {"position": [10.5, 6.2, 11.8], "target": [0.0, 1.5, 0.0], "fov": 45},
        "props": [
            {"id": "observation_deck", "kind": "deck", "size": [6.2, 0.3, 6.2], "pos": [0.0, 0.15, 0.0], "color": "#1E293B"},
            {"id": "orbital_ring", "kind": "habitat", "size": [4.6, 0.4, 0.8], "pos": [0.0, 3.4, -4.2], "color": "#334155"},
            {"id": "sensor_mast", "kind": "mast", "size": [0.6, 3.8, 0.6], "pos": [-4.4, 1.9, -2.8], "color": "#0284C7"},
        ],
    },
    "architecture_presentation": {
        "template_id": "architecture_presentation",
        "name": "Architecture Presentation",
        "category": "Architecture",
        "backdrop_hex": "#0F172A",
        "floor_hex": "#1E293B",
        "accent_hex": "#34D399",
        "lighting_preset": {"key_temp": "#fffbeb", "key_intensity": 1.95, "fill_hex": "#94a3b8", "fill_intensity": 0.85},
        "camera_rig": {"position": [12.5, 8.2, 12.5], "target": [0.0, 2.0, 0.0], "fov": 42},
        "props": [
            {"id": "scale_model_table", "kind": "table", "size": [5.6, 0.8, 5.6], "pos": [0.0, 0.4, 0.0], "color": "#334155"},
            {"id": "pavilion_mass", "kind": "building", "size": [3.2, 2.4, 2.6], "pos": [0.0, 2.0, 0.0], "color": "#CBD5E1"},
        ],
    },
    "product_demonstration": {
        "template_id": "product_demonstration",
        "name": "Product Demonstration",
        "category": "Commercial",
        "backdrop_hex": "#111827",
        "floor_hex": "#1F2937",
        "accent_hex": "#F472B6",
        "lighting_preset": {"key_temp": "#ffffff", "key_intensity": 2.05, "fill_hex": "#f472b6", "fill_intensity": 0.75},
        "camera_rig": {"position": [7.5, 4.2, 8.5], "target": [0.0, 1.1, 0.0], "fov": 38},
        "props": [
            {"id": "turntable_plinth", "kind": "turntable", "size": [3.2, 0.45, 3.2], "pos": [0.0, 0.225, 0.0], "color": "#374151"},
            {"id": "hero_display", "kind": "product_rig", "size": [1.2, 1.4, 0.8], "pos": [2.2, 0.7, -1.8], "color": "#6B7280"},
        ],
    },
    "cinematic_documentary": {
        "template_id": "cinematic_documentary",
        "name": "Cinematic Documentary",
        "category": "Documentary",
        "backdrop_hex": "#0B0F17",
        "floor_hex": "#171E2E",
        "accent_hex": "#F59E0B",
        "lighting_preset": {"key_temp": "#fed7aa", "key_intensity": 1.75, "fill_hex": "#64748b", "fill_intensity": 0.6},
        "camera_rig": {"position": [9.4, 4.6, 10.6], "target": [0.0, 1.4, 0.0], "fov": 36},
        "props": [
            {"id": "interview_desk", "kind": "desk", "size": [2.4, 0.75, 1.1], "pos": [0.0, 0.375, -1.2], "color": "#3F2E21"},
            {"id": "timeline_wall", "kind": "wall", "size": [7.8, 3.2, 0.22], "pos": [0.0, 1.6, -4.4], "color": "#1E293B"},
        ],
    },
}


class WorldTemplateBuilder:
    """Procedural 3D scene template generator, glTF exporter, and Visual Asset Inspector registry."""

    def __init__(self, db: Database) -> None:
        self.db = db

    @staticmethod
    def list_templates() -> list[dict[str, Any]]:
        return [
            {
                "template_id": t["template_id"],
                "name": t["name"],
                "category": t["category"],
                "accent_hex": t["accent_hex"],
                "props_count": len(t["props"]),
                "camera_rig": t["camera_rig"],
                "lighting_preset": t["lighting_preset"],
            }
            for t in SCENE_TEMPLATES.values()
        ]

    @staticmethod
    def get_template(template_id: str) -> dict[str, Any]:
        key = template_id.strip().lower()
        if key not in SCENE_TEMPLATES:
            raise KeyError(f"Unknown 3D scene template: {template_id}")
        return SCENE_TEMPLATES[key]

    def build_template_gltf(self, template_id: str, title: str = "") -> tuple[dict[str, Any], dict[str, Any]]:
        tpl = self.get_template(template_id)
        binary_chunks = bytearray()
        buffer_views: list[dict[str, Any]] = []
        accessors: list[dict[str, Any]] = []
        meshes: list[dict[str, Any]] = []
        materials: list[dict[str, Any]] = []
        nodes: list[dict[str, Any]] = []

        def add_mat(name: str, hex_col: str, rough: float = 0.55) -> int:
            idx = len(materials)
            materials.append(
                {
                    "name": name,
                    "pbrMetallicRoughness": {
                        "baseColorFactor": _hex_to_rgba(hex_col),
                        "metallicFactor": 0.22,
                        "roughnessFactor": rough,
                    },
                }
            )
            return idx

        def add_box(name: str, sx: float, sy: float, sz: float, mat_idx: int) -> int:
            pos, norm, ind = _box_mesh_data(sx * 0.5, sy * 0.5, sz * 0.5)

            def push(raw: bytes, target: int) -> int:
                while len(binary_chunks) % 4 != 0:
                    binary_chunks.append(0)
                off = len(binary_chunks)
                binary_chunks.extend(raw)
                bv = len(buffer_views)
                buffer_views.append({"buffer": 0, "byteOffset": off, "byteLength": len(raw), "target": target})
                return bv

            bv_pos = push(b"".join(struct.pack("<3f", *v) for v in pos), 34962)
            bv_norm = push(b"".join(struct.pack("<3f", *n) for n in norm), 34962)
            bv_ind = push(b"".join(struct.pack("<H", i) for i in ind), 34963)
            min_xyz = [round(min(v[i] for v in pos), 5) for i in range(3)]
            max_xyz = [round(max(v[i] for v in pos), 5) for i in range(3)]

            acc_p = len(accessors)
            accessors.append({"bufferView": bv_pos, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": min_xyz, "max": max_xyz})
            acc_n = len(accessors)
            accessors.append({"bufferView": bv_norm, "componentType": 5126, "count": len(norm), "type": "VEC3"})
            acc_i = len(accessors)
            accessors.append({"bufferView": bv_ind, "componentType": 5123, "count": len(ind), "type": "SCALAR"})

            m_idx = len(meshes)
            meshes.append(
                {"name": name, "primitives": [{"attributes": {"POSITION": acc_p, "NORMAL": acc_n}, "indices": acc_i, "material": mat_idx}]}
            )
            return m_idx

        mat_floor = add_mat("TemplateFloor", str(tpl["floor_hex"]), rough=0.72)
        floor_mesh = add_box("TemplateFloorMesh", 24.0, 0.2, 24.0, mat_floor)
        child_nodes: list[int] = []

        floor_node = len(nodes)
        nodes.append({"name": f"{tpl['template_id']}_floor", "mesh": floor_mesh, "translation": [0.0, -0.1, 0.0]})
        child_nodes.append(floor_node)

        for prop in tpl["props"]:
            mat_p = add_mat(f"Mat_{prop['id']}", str(prop["color"]), rough=0.45)
            sx, sy, sz = prop["size"]
            mesh_p = add_box(f"Prop_{prop['id']}", float(sx), float(sy), float(sz), mat_p)
            n_idx = len(nodes)
            nodes.append({"name": str(prop["id"]), "mesh": mesh_p, "translation": [float(v) for v in prop["pos"]]})
            child_nodes.append(n_idx)

        root_idx = len(nodes)
        nodes.append(
            {
                "name": f"SCENE_TEMPLATE_{tpl['template_id'].upper()}",
                "children": child_nodes,
                "extras": {
                    "template_id": tpl["template_id"],
                    "title": title or tpl["name"],
                    "lighting_preset": tpl["lighting_preset"],
                    "camera_rig": tpl["camera_rig"],
                },
            }
        )

        b64 = base64.b64encode(bytes(binary_chunks)).decode("ascii")
        gltf_doc = {
            "asset": {"version": "2.0", "generator": "ZERO 2.0 WorldTemplateBuilder"},
            "scene": 0,
            "scenes": [{"name": tpl["name"], "nodes": [root_idx]}],
            "nodes": nodes,
            "meshes": meshes,
            "materials": materials,
            "accessors": accessors,
            "bufferViews": buffer_views,
            "buffers": [{"byteLength": len(binary_chunks), "uri": f"data:application/octet-stream;base64,{b64}"}],
        }
        stats = {
            "template_id": tpl["template_id"],
            "nodes_count": len(nodes),
            "meshes_count": len(meshes),
            "buffer_bytes": len(binary_chunks),
        }
        return gltf_doc, stats

    def register_asset(
        self,
        *,
        project_id: str | None,
        asset_type: str,
        source: str,
        fmt: str,
        license_name: str,
        dimensions: dict[str, Any],
        file_path: str,
        usage: dict[str, Any],
    ) -> dict[str, Any]:
        asset_id = f"AST-{uuid.uuid4().hex[:8].upper()}"
        now = utc_now_iso()
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO asset_registry (
                    asset_id, project_id, asset_type, source, format, license,
                    dimensions_json, file_path, usage_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    asset_id,
                    project_id,
                    asset_type,
                    source,
                    fmt,
                    license_name,
                    self.db.dumps(dimensions),
                    file_path,
                    self.db.dumps(usage),
                    now,
                ),
            )
        return {
            "asset_id": asset_id,
            "project_id": project_id,
            "asset_type": asset_type,
            "source": source,
            "format": fmt,
            "license": license_name,
            "dimensions": dimensions,
            "file_path": file_path,
            "usage": usage,
            "created_at": now,
        }

    def list_assets(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            if project_id:
                rows = conn.execute(
                    "SELECT * FROM asset_registry WHERE project_id = ? ORDER BY created_at DESC",
                    (project_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM asset_registry ORDER BY created_at DESC LIMIT 60").fetchall()
        return [
            {
                "asset_id": r["asset_id"],
                "project_id": r["project_id"],
                "asset_type": r["asset_type"],
                "source": r["source"],
                "format": r["format"],
                "license": r["license"],
                "dimensions": self.db.loads(r["dimensions_json"], {}),
                "file_path": r["file_path"],
                "usage": self.db.loads(r["usage_json"], {}),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
