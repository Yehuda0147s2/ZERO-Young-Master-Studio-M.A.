"""Persistent project registry and workspace directory management."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.permissions import resolve_confined_path, sanitize_text_input, validate_identifier
from memory.database import Database, utc_now_iso


@dataclass
class ProjectRecord:
    project_id: str
    title: str
    objective: str
    status: str
    workspace_path: str
    created_at: str
    updated_at: str
    completed_at: str | None
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "title": self.title,
            "objective": self.objective,
            "status": self.status,
            "workspace_path": self.workspace_path,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
            "metadata": self.metadata,
        }


class ProjectManager:
    """Creates, inspects, and updates production projects on disk and in SQLite."""

    def __init__(self, db: Database, root_dir: Path, projects_dir: Path) -> None:
        self.db = db
        self.root_dir = root_dir.resolve()
        self.projects_dir = projects_dir.resolve()
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def create_project(
        self,
        title: str,
        objective: str | None = None,
        metadata: dict[str, Any] | None = None,
        project_id: str | None = None,
    ) -> ProjectRecord:
        clean_title = sanitize_text_input(title, max_length=200)
        clean_objective = sanitize_text_input(objective or clean_title, max_length=2000)
        pid = project_id or f"PRJ-{uuid.uuid4().hex[:8].upper()}"
        validate_identifier(pid, "project_id")

        workspace = resolve_confined_path(self.projects_dir, pid)
        (workspace / "inputs").mkdir(parents=True, exist_ok=True)
        (workspace / "outputs").mkdir(parents=True, exist_ok=True)
        (workspace / "logs").mkdir(parents=True, exist_ok=True)

        rel_workspace = str(workspace.relative_to(self.root_dir))
        now = utc_now_iso()
        meta = dict(metadata or {})

        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO projects (
                    project_id, title, objective, status, workspace_path,
                    created_at, updated_at, completed_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?)
                """,
                (
                    pid,
                    clean_title,
                    clean_objective,
                    "CREATED",
                    rel_workspace,
                    now,
                    now,
                    self.db.dumps(meta),
                ),
            )
        return self.get_project(pid)

    def get_project(self, project_id: str) -> ProjectRecord:
        validate_identifier(project_id, "project_id")
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM projects WHERE project_id = ?", (project_id,)
            ).fetchone()
        if row is None:
            raise KeyError(f"Project not found: {project_id}")
        return self._row_to_record(row)

    def list_projects(self) -> list[ProjectRecord]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM projects ORDER BY created_at DESC"
            ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def update_status(
        self,
        project_id: str,
        status: str,
        metadata_updates: dict[str, Any] | None = None,
    ) -> ProjectRecord:
        existing = self.get_project(project_id)
        merged_meta = dict(existing.metadata)
        if metadata_updates:
            merged_meta.update(metadata_updates)

        now = utc_now_iso()
        completed_at = now if status == "COMPLETED" else existing.completed_at
        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE projects
                SET status = ?, updated_at = ?, completed_at = ?, metadata_json = ?
                WHERE project_id = ?
                """,
                (status, now, completed_at, self.db.dumps(merged_meta), project_id),
            )
        return self.get_project(project_id)

    # ---- ZERO 2.0 Professional Project Management ----

    def add_tag(self, project_id: str, tag: str) -> list[str]:
        self.get_project(project_id)
        clean_tag = sanitize_text_input(tag, max_length=40).lower().replace(" ", "_")
        now = utc_now_iso()
        with self.db.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO project_tags (project_id, tag, created_at) VALUES (?, ?, ?)",
                (project_id, clean_tag, now),
            )
        return self.list_tags(project_id)

    def list_tags(self, project_id: str) -> list[str]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT tag FROM project_tags WHERE project_id = ? ORDER BY tag ASC",
                (project_id,),
            ).fetchall()
        return [str(r["tag"]) for r in rows]

    def set_archived(self, project_id: str, archived: bool) -> dict[str, Any]:
        self.get_project(project_id)
        now = utc_now_iso()
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO project_lifecycle (project_id, archived, template_name, updated_at)
                VALUES (?, ?, NULL, ?)
                ON CONFLICT(project_id) DO UPDATE SET archived = excluded.archived, updated_at = excluded.updated_at
                """,
                (project_id, 1 if archived else 0, now),
            )
        return {"project_id": project_id, "archived": archived, "updated_at": now}

    def save_version(self, project_id: str, summary: str = "Checkpoint snapshot") -> dict[str, Any]:
        proj = self.get_project(project_id)
        ws = resolve_confined_path(self.root_dir, proj.workspace_path)
        outputs_dir = ws / "outputs"
        files = sorted(
            str(p.relative_to(ws)) for p in outputs_dir.rglob("*") if p.is_file()
        ) if outputs_dir.exists() else []
        now = utc_now_iso()
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(version_number), 0) AS mv FROM project_versions WHERE project_id = ?",
                (project_id,),
            ).fetchone()
            next_num = int(row["mv"]) + 1 if row else 1
            vid = f"VER-{project_id}-{next_num:03d}"
            snapshot = {
                "title": proj.title,
                "objective": proj.objective,
                "status": proj.status,
                "metadata": proj.metadata,
                "output_files": files,
            }
            conn.execute(
                """
                INSERT INTO project_versions (version_id, project_id, version_number, summary, snapshot_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (vid, project_id, next_num, sanitize_text_input(summary, 200), self.db.dumps(snapshot), now),
            )
        return {"version_id": vid, "project_id": project_id, "version_number": next_num, "summary": summary, "created_at": now}

    def list_versions(self, project_id: str) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM project_versions WHERE project_id = ? ORDER BY version_number DESC",
                (project_id,),
            ).fetchall()
        return [
            {
                "version_id": r["version_id"],
                "project_id": r["project_id"],
                "version_number": int(r["version_number"]),
                "summary": r["summary"],
                "snapshot": self.db.loads(r["snapshot_json"], {}),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def duplicate_project(self, project_id: str, new_title: str | None = None) -> ProjectRecord:
        import shutil

        src = self.get_project(project_id)
        dup_title = new_title or f"{src.title} (Copy)"
        dup = self.create_project(
            title=dup_title,
            objective=src.objective,
            metadata={**src.metadata, "duplicated_from": src.project_id},
        )
        src_ws = resolve_confined_path(self.root_dir, src.workspace_path)
        dst_ws = resolve_confined_path(self.root_dir, dup.workspace_path)
        for sub in ("inputs", "outputs"):
            s_dir = src_ws / sub
            d_dir = dst_ws / sub
            if s_dir.is_dir():
                shutil.copytree(s_dir, d_dir, dirs_exist_ok=True)
        for tag in self.list_tags(src.project_id):
            self.add_tag(dup.project_id, tag)
        self.save_version(dup.project_id, summary=f"Duplicated from {src.project_id}")
        return dup

    def export_backup_bundle(self, project_id: str, target_rel_path: str | None = None) -> dict[str, Any]:
        import json

        proj = self.get_project(project_id)
        ws = resolve_confined_path(self.root_dir, proj.workspace_path)
        outputs_dir = ws / "outputs"
        files_map: dict[str, str] = {}
        if outputs_dir.is_dir():
            for p in sorted(outputs_dir.rglob("*")):
                if p.is_file() and p.stat().st_size <= 250_000 and p.suffix.lower() in {".json", ".md", ".srt", ".svg", ".txt", ".html", ".gltf"}:
                    files_map[str(p.relative_to(outputs_dir))] = p.read_text(encoding="utf-8", errors="replace")

        bundle = {
            "bundle_version": "2.0",
            "project": proj.to_dict(),
            "tags": self.list_tags(project_id),
            "versions": self.list_versions(project_id),
            "files": files_map,
            "exported_at": utc_now_iso(),
        }
        backups_dir = ws / "backups"
        backups_dir.mkdir(parents=True, exist_ok=True)
        dest = (
            resolve_confined_path(self.root_dir, target_rel_path)
            if target_rel_path
            else backups_dir / f"{project_id}_backup.json"
        )
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return {
            "project_id": project_id,
            "backup_path": str(dest.relative_to(self.root_dir)),
            "file_count": len(files_map),
            "bytes": dest.stat().st_size,
        }

    def restore_backup_bundle(self, backup_rel_path: str) -> ProjectRecord:
        import json

        src = resolve_confined_path(self.root_dir, backup_rel_path)
        if not src.is_file():
            raise FileNotFoundError(f"Backup bundle not found: {backup_rel_path}")
        bundle = json.loads(src.read_text(encoding="utf-8"))
        pinfo = bundle["project"]
        restored = self.create_project(
            title=f"{pinfo['title']} (Restored)",
            objective=pinfo["objective"],
            metadata={**pinfo.get("metadata", {}), "restored_from": pinfo["project_id"]},
        )
        dst_outputs = resolve_confined_path(self.root_dir, restored.workspace_path) / "outputs"
        for rel_name, text in bundle.get("files", {}).items():
            out_file = resolve_confined_path(dst_outputs, rel_name)
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text(str(text), encoding="utf-8")
        for tag in bundle.get("tags", []):
            self.add_tag(restored.project_id, str(tag))
        self.save_version(restored.project_id, summary=f"Restored from {src.name}")
        return restored

    def search_projects(
        self,
        *,
        query: str = "",
        tag: str | None = None,
        include_archived: bool = True,
    ) -> list[dict[str, Any]]:
        q = query.strip().lower()
        results: list[dict[str, Any]] = []
        with self.db.connect() as conn:
            lifecycle_rows = conn.execute("SELECT project_id, archived FROM project_lifecycle").fetchall()
            archived_map = {r["project_id"]: bool(r["archived"]) for r in lifecycle_rows}
        for p in self.list_projects():
            is_arch = archived_map.get(p.project_id, False)
            if not include_archived and is_arch:
                continue
            tags = self.list_tags(p.project_id)
            if tag and tag.lower() not in tags:
                continue
            if q and (q not in p.title.lower() and q not in p.objective.lower() and q not in p.project_id.lower()):
                continue
            ws = resolve_confined_path(self.root_dir, p.workspace_path)
            size_bytes = sum(f.stat().st_size for f in ws.rglob("*") if f.is_file()) if ws.is_dir() else 0
            results.append(
                {
                    **p.to_dict(),
                    "tags": tags,
                    "archived": is_arch,
                    "storage_bytes": size_bytes,
                    "versions_count": len(self.list_versions(p.project_id)),
                }
            )
        return results

    def _row_to_record(self, row: Any) -> ProjectRecord:
        return ProjectRecord(
            project_id=row["project_id"],
            title=row["title"],
            objective=row["objective"],
            status=row["status"],
            workspace_path=row["workspace_path"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            completed_at=row["completed_at"],
            metadata=self.db.loads(row["metadata_json"], {}),
        )
