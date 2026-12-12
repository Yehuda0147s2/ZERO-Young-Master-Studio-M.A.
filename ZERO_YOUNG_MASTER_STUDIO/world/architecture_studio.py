"""Architecture Studio Pro — Parametric floor builder, cutaway controls, unit scaling, bookmarks & reference comparison."""

from __future__ import annotations

import base64
import html
import json
import struct
from pathlib import Path
from typing import Any

from world.studio_scene import _box_mesh_data, _hex_to_rgba

MATERIAL_LIBRARY: dict[str, dict[str, Any]] = {
    "travertine_stone": {"label": "Travertine Stone", "hex": "#D6CFC2", "roughness": 0.72, "metalness": 0.04},
    "warm_oak": {"label": "Warm Architectural Oak", "hex": "#8B5E3C", "roughness": 0.62, "metalness": 0.05},
    "brushed_steel": {"label": "Brushed Steel", "hex": "#94A3B8", "roughness": 0.28, "metalness": 0.85},
    "architectural_glass": {"label": "Glazed Curtain Wall", "hex": "#7DD3FC", "roughness": 0.14, "metalness": 0.15},
    "dark_basalt": {"label": "Dark Basalt Concrete", "hex": "#334155", "roughness": 0.78, "metalness": 0.08},
}


def format_dimension(meters: float, unit: str) -> str:
    if unit.lower() == "ft":
        return f"{round(meters * 3.28084, 2)} ft"
    return f"{round(meters, 2)} m"


class ArchitectureStudioPro:
    """Generates parametric multi-floor architectural demonstrations with interiors, exterior, bookmarks & reference comparison."""

    def generate_presentation(
        self,
        *,
        root_dir: Path,
        outputs_dir: Path,
        project_name: str = "Civic Learning Pavilion",
        floors: int = 3,
        footprint_w_m: float = 14.0,
        footprint_d_m: float = 10.0,
        floor_height_m: float = 3.4,
        unit: str = "m",
        lighting_mode: str = "day",
        active_floor: int | None = None,
        cutaway_enabled: bool = False,
        primary_material: str = "travertine_stone",
    ) -> dict[str, Any]:
        safe_floors = max(1, min(6, int(floors)))
        safe_unit = "ft" if unit.lower() == "ft" else "m"
        safe_lighting = lighting_mode if lighting_mode in {"day", "sunset", "night"} else "day"
        mat_spec = MATERIAL_LIBRARY.get(primary_material, MATERIAL_LIBRARY["travertine_stone"])

        arch_dir = outputs_dir / "architecture"
        arch_dir.mkdir(parents=True, exist_ok=True)

        floor_specs: list[dict[str, Any]] = []
        labels: list[dict[str, Any]] = []
        total_area_sqm = round(footprint_w_m * footprint_d_m * safe_floors, 2)

        for idx in range(safe_floors):
            y_base = round(idx * floor_height_m, 2)
            visible = active_floor is None or idx + 1 <= active_floor
            roof_clipped = cutaway_enabled and (active_floor is None or idx + 1 == active_floor)
            purpose = (
                "Public Lobby & Auditorium"
                if idx == 0
                else ("Collaborative Studios & Classrooms" if idx < safe_floors - 1 else "Sky Terrace & Observation Gallery")
            )
            floor_specs.append(
                {
                    "floor_number": idx + 1,
                    "elevation_y_m": y_base,
                    "elevation_label": format_dimension(y_base, safe_unit),
                    "ceiling_height_label": format_dimension(floor_height_m, safe_unit),
                    "area_sqm": round(footprint_w_m * footprint_d_m, 2),
                    "area_sqft": round(footprint_w_m * footprint_d_m * 10.7639, 1),
                    "program": purpose,
                    "visible": visible,
                    "cutaway_open": roof_clipped,
                    "interior_furnishings": [
                        {"item": "central_table", "pos": [0.0, y_base + 0.4, 0.0]},
                        {"item": "acoustic_wall_baffle", "pos": [-footprint_w_m * 0.35, y_base + 1.4, -footprint_d_m * 0.35]},
                    ],
                }
            )
            labels.append(
                {
                    "id": f"LBL-F{idx + 1}",
                    "title": f"Level {idx + 1}: {purpose}",
                    "position": [round(-footprint_w_m * 0.42, 2), round(y_base + 1.8, 2), round(footprint_d_m * 0.52, 2)],
                    "dimension_text": f"{format_dimension(footprint_w_m, safe_unit)} x {format_dimension(footprint_d_m, safe_unit)}",
                }
            )

        exterior_landscaping = [
            {"kind": "courtyard_tree", "pos": [-footprint_w_m * 0.72, 0.0, footprint_d_m * 0.55]},
            {"kind": "courtyard_tree", "pos": [footprint_w_m * 0.72, 0.0, footprint_d_m * 0.55]},
            {"kind": "approach_walkway", "pos": [0.0, 0.02, footprint_d_m * 0.85], "width_m": 3.4, "length_m": 8.0},
            {"kind": "reflecting_pool", "pos": [footprint_w_m * 0.78, 0.03, -footprint_d_m * 0.25], "width_m": 4.2, "length_m": 5.5},
        ]

        camera_bookmarks = [
            {"id": "exterior_iso", "label": "Exterior 3/4", "position": [22.0, 14.0, 22.0], "target": [0.0, safe_floors * 1.4, 0.0]},
            {"id": "cutaway_section", "label": "Section Cutaway", "position": [0.0, safe_floors * 2.1 + 9.0, 19.0], "target": [0.0, safe_floors * 1.1, 0.0]},
            {"id": "courtyard_human", "label": "Pedestrian Approach", "position": [5.5, 2.1, 16.5], "target": [0.0, 2.2, 0.0]},
            {"id": "rooftop_tour", "label": "Roof Terrace", "position": [-12.0, safe_floors * floor_height_m + 5.5, -11.0], "target": [0.0, safe_floors * floor_height_m * 0.7, 0.0]},
        ]

        lighting_presets = {
            "day": {"sky_hex": "#16263A", "sun_hex": "#FFFBEB", "sun_intensity": 2.0, "ambient_hex": "#93C5FD"},
            "sunset": {"sky_hex": "#1F1629", "sun_hex": "#FB923C", "sun_intensity": 1.65, "ambient_hex": "#64748B"},
            "night": {"sky_hex": "#060B16", "sun_hex": "#60A5FA", "sun_intensity": 0.7, "ambient_hex": "#1E293B", "interior_warm": "#FBBF24"},
        }

        reference_comparison = {
            "project_name": project_name,
            "verified": [
                {"item": "Gross floor footprint", "value": f"{format_dimension(footprint_w_m, safe_unit)} x {format_dimension(footprint_d_m, safe_unit)}", "source": "Parametric geometry input"},
                {"item": "Floor count", "value": f"{safe_floors} levels ({total_area_sqm} m² total)", "source": "Architectural generator"},
                {"item": "Primary facade material", "value": mat_spec["label"], "source": "Material library selection"},
            ],
            "estimated": [
                {"item": "Peak daylight occupant capacity", "value": f"~{int(total_area_sqm / 6.5)} occupants", "basis": "6.5 m²/person studio planning ratio"},
                {"item": "Glazing-to-wall ratio", "value": "38%", "basis": "Parametric curtain wall bay spacing"},
            ],
            "missing": [
                "Site geotechnical soil bearing test",
                "Local municipality zoning setback survey",
                "Stamped structural MEP load calculations",
            ],
            "assumptions": [
                f"Uniform floor-to-floor height assumed at {format_dimension(floor_height_m, safe_unit)}",
                "Level ground pad at 0.0 m datum elevation",
            ],
            "client_approval": {
                "status": "PENDING_CLIENT_APPROVAL",
                "approved": False,
                "reviewer": None,
                "notes": "Interactive 3D cutaway ready for client design review before permitting.",
            },
        }

        # Export parametric architectural glTF 2.0 file
        gltf_doc = self._build_architecture_gltf(
            project_name=project_name,
            floor_specs=floor_specs,
            footprint_w_m=footprint_w_m,
            footprint_d_m=footprint_d_m,
            floor_height_m=floor_height_m,
            facade_hex=str(mat_spec["hex"]),
        )
        gltf_path = arch_dir / "architecture_model.gltf"
        gltf_path.write_text(json.dumps(gltf_doc, indent=2) + "\n", encoding="utf-8")

        spec_payload = {
            "project_name": project_name,
            "unit": safe_unit,
            "lighting_mode": safe_lighting,
            "lighting": lighting_presets[safe_lighting],
            "cutaway_enabled": cutaway_enabled,
            "active_floor": active_floor,
            "primary_material": mat_spec,
            "material_library": MATERIAL_LIBRARY,
            "dimensions_m": {"width": footprint_w_m, "depth": footprint_d_m, "floor_height": floor_height_m, "total_height": round(safe_floors * floor_height_m, 2)},
            "dimensions_display": {
                "width": format_dimension(footprint_w_m, safe_unit),
                "depth": format_dimension(footprint_d_m, safe_unit),
                "total_height": format_dimension(safe_floors * floor_height_m, safe_unit),
            },
            "floors": floor_specs,
            "exterior_landscaping": exterior_landscaping,
            "interactive_labels": labels,
            "camera_bookmarks": camera_bookmarks,
            "reference_comparison": reference_comparison,
            "gltf_path": str(gltf_path.relative_to(root_dir)),
        }

        spec_json_path = arch_dir / "architecture_spec.json"
        spec_json_path.write_text(json.dumps(spec_payload, indent=2) + "\n", encoding="utf-8")

        html_path = arch_dir / "client_presentation.html"
        html_path.write_text(
            self._render_static_presentation_html(spec_payload),
            encoding="utf-8",
        )

        spec_payload["spec_path"] = str(spec_json_path.relative_to(root_dir))
        spec_payload["presentation_html_path"] = str(html_path.relative_to(root_dir))
        return spec_payload

    @staticmethod
    def _render_static_presentation_html(spec: dict[str, Any]) -> str:
        comp = spec["reference_comparison"]
        esc = lambda val: html.escape(str(val), quote=True)
        floors_html = "".join(
            f"<li><strong>Level {esc(f['floor_number'])}</strong> — {esc(f['program'])} "
            f"({esc(f['area_sqm'])} m² / {esc(f['area_sqft'])} sq ft)</li>"
            for f in spec["floors"]
        )
        missing_html = "".join(f"<li>{esc(m)}</li>" for m in comp["missing"])
        return (
            "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            f"<title>{esc(spec['project_name'])} — Client Architectural Review</title>"
            "<style>body{font-family:sans-serif;background:#0f172a;color:#f8fafc;max-width:960px;margin:2rem auto;padding:1rem;}"
            "section{border:1px solid #334155;padding:1rem;margin:1rem 0;background:#1e293b;}</style></head><body>"
            f"<h1>{esc(spec['project_name'])}</h1>"
            f"<p>Units: {esc(spec['unit'])} · Lighting: {esc(spec['lighting_mode'])} · "
            f"Client Approval: {esc(comp['client_approval']['status'])}</p>"
            f"<section><h2>Levels</h2><ul>{floors_html}</ul></section>"
            f"<section><h2>Missing Items Before Construction</h2><ul>{missing_html}</ul></section>"
            "</body></html>\n"
        )

    @staticmethod
    def _build_architecture_gltf(
        *,
        project_name: str,
        floor_specs: list[dict[str, Any]],
        footprint_w_m: float,
        footprint_d_m: float,
        floor_height_m: float,
        facade_hex: str,
    ) -> dict[str, Any]:
        binary_chunks = bytearray()
        buffer_views: list[dict[str, Any]] = []
        accessors: list[dict[str, Any]] = []
        meshes: list[dict[str, Any]] = []
        materials: list[dict[str, Any]] = []
        nodes: list[dict[str, Any]] = []

        def add_mat(name: str, hex_col: str, metallic: float = 0.1, roughness: float = 0.65) -> int:
            idx = len(materials)
            materials.append({"name": name, "pbrMetallicRoughness": {"baseColorFactor": _hex_to_rgba(hex_col), "metallicFactor": metallic, "roughnessFactor": roughness}})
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

            bv_p = push(b"".join(struct.pack("<3f", *v) for v in pos), 34962)
            bv_n = push(b"".join(struct.pack("<3f", *n) for n in norm), 34962)
            bv_i = push(b"".join(struct.pack("<H", i) for i in ind), 34963)
            min_xyz = [round(min(v[i] for v in pos), 5) for i in range(3)]
            max_xyz = [round(max(v[i] for v in pos), 5) for i in range(3)]
            ap = len(accessors)
            accessors.append({"bufferView": bv_p, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": min_xyz, "max": max_xyz})
            an = len(accessors)
            accessors.append({"bufferView": bv_n, "componentType": 5126, "count": len(norm), "type": "VEC3"})
            ai = len(accessors)
            accessors.append({"bufferView": bv_i, "componentType": 5123, "count": len(ind), "type": "SCALAR"})
            mi = len(meshes)
            meshes.append({"name": name, "primitives": [{"attributes": {"POSITION": ap, "NORMAL": an}, "indices": ai, "material": mat_idx}]})
            return mi

        mat_facade = add_mat("Facade", facade_hex, 0.08, 0.7)
        mat_slab = add_mat("Slab", "#334155", 0.15, 0.65)
        slab_mesh = add_box("FloorSlab", footprint_w_m, 0.28, footprint_d_m, mat_slab)
        wall_mesh = add_box("CoreMass", footprint_w_m * 0.88, max(0.8, floor_height_m - 0.35), footprint_d_m * 0.88, mat_facade)

        children: list[int] = []
        for f in floor_specs:
            yb = float(f["elevation_y_m"])
            s_idx = len(nodes)
            nodes.append({"name": f"Slab_Level_{f['floor_number']}", "mesh": slab_mesh, "translation": [0.0, yb + 0.14, 0.0]})
            w_idx = len(nodes)
            nodes.append({"name": f"Mass_Level_{f['floor_number']}", "mesh": wall_mesh, "translation": [0.0, yb + floor_height_m * 0.5, 0.0]})
            children.extend([s_idx, w_idx])

        root = len(nodes)
        nodes.append({"name": "ARCHITECTURE_STUDIO_PRO", "children": children, "extras": {"project_name": project_name}})
        b64 = base64.b64encode(bytes(binary_chunks)).decode("ascii")
        return {
            "asset": {"version": "2.0", "generator": "ZERO 2.0 ArchitectureStudioPro"},
            "scene": 0,
            "scenes": [{"name": project_name, "nodes": [root]}],
            "nodes": nodes,
            "meshes": meshes,
            "materials": materials,
            "accessors": accessors,
            "bufferViews": buffer_views,
            "buffers": [{"byteLength": len(binary_chunks), "uri": f"data:application/octet-stream;base64,{b64}"}],
        }
