"""SQLite-backed local GGUF model registry and directory discovery."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

from core.permissions import validate_identifier
from integrations.llm.gguf_inspector import inspect_gguf_file
from integrations.llm.types import ModelRecord
from memory.database import Database, utc_now_iso


def _slug_name(stem: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "-", stem).strip("-")
    return (cleaned or f"model-{uuid.uuid4().hex[:6]}")[:64]


class ModelRegistry:
    """Persists registered GGUF models and per-agent model assignments in SQLite."""

    def __init__(self, db: Database, models_dir: Path) -> None:
        self.db = db
        self.models_dir = models_dir.resolve()
        self.models_dir.mkdir(parents=True, exist_ok=True)

    def discover_local_gguf(self) -> list[Path]:
        """Scan assets/models/ for .gguf files without downloading anything."""
        if not self.models_dir.exists():
            return []
        return sorted(p.resolve() for p in self.models_dir.rglob("*.gguf") if p.is_file())

    def register_model(
        self,
        model_path: Path | str,
        name: str | None = None,
        context_override: int | None = None,
    ) -> ModelRecord:
        resolved = Path(model_path).expanduser().resolve()
        info = inspect_gguf_file(resolved)
        model_name = validate_identifier(name or _slug_name(resolved.stem), "model_name")
        ctx_len = max(256, int(context_override or info["context_length"]))
        now = utc_now_iso()

        with self.db.connect() as conn:
            existing = conn.execute(
                "SELECT model_id FROM models WHERE name = ? OR file_path = ?",
                (model_name, str(resolved)),
            ).fetchone()
            model_id = (
                existing["model_id"]
                if existing
                else f"MDL-{uuid.uuid4().hex[:8].upper()}"
            )
            conn.execute(
                """
                INSERT INTO models (
                    model_id, name, file_path, format, architecture, quantization,
                    context_length, estimated_ram_mb, file_size_bytes, sha256,
                    loaded, health_status, metadata_json, registered_at, last_used_at
                ) VALUES (?, ?, ?, 'gguf', ?, ?, ?, ?, ?, ?, 0, 'VALIDATED', ?, ?, NULL)
                ON CONFLICT(model_id) DO UPDATE SET
                    name = excluded.name,
                    file_path = excluded.file_path,
                    architecture = excluded.architecture,
                    quantization = excluded.quantization,
                    context_length = excluded.context_length,
                    estimated_ram_mb = excluded.estimated_ram_mb,
                    file_size_bytes = excluded.file_size_bytes,
                    sha256 = excluded.sha256,
                    health_status = 'VALIDATED',
                    metadata_json = excluded.metadata_json
                """,
                (
                    model_id,
                    model_name,
                    str(resolved),
                    str(info["architecture"]),
                    str(info["quantization"]),
                    ctx_len,
                    int(info["estimated_ram_mb"]),
                    int(info["file_size_bytes"]),
                    str(info["sha256"]),
                    self.db.dumps(
                        {
                            "gguf_version": info["gguf_version"],
                            "tensor_count": info["tensor_count"],
                            "metadata_kv_count": info["metadata_kv_count"],
                            "model_name": info["model_name"],
                        }
                    ),
                    now,
                ),
            )
        return self.get_model(model_id)

    def get_model(self, model_ref: str) -> ModelRecord:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM models WHERE model_id = ? OR name = ?",
                (model_ref, model_ref),
            ).fetchone()
        if row is None:
            raise KeyError(f"Registered model not found: {model_ref}")
        return self._row_to_record(row)

    def list_models(self) -> list[ModelRecord]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM models ORDER BY registered_at DESC").fetchall()
        return [self._row_to_record(r) for r in rows]

    def set_loaded_state(self, model_id: str, loaded: bool, health_status: str | None = None) -> ModelRecord:
        now = utc_now_iso()
        with self.db.connect() as conn:
            if loaded:
                conn.execute(
                    """
                    UPDATE models
                    SET loaded = 1, last_used_at = ?, health_status = COALESCE(?, health_status)
                    WHERE model_id = ?
                    """,
                    (now, health_status, model_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE models
                    SET loaded = 0, health_status = COALESCE(?, health_status)
                    WHERE model_id = ?
                    """,
                    (health_status, model_id),
                )
        return self.get_model(model_id)

    def assign_to_agent(
        self,
        agent_id: str,
        model_ref: str,
        max_tokens: int = 512,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        model = self.get_model(model_ref)
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_model_assignments (agent_id, model_id, max_tokens, temperature, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(agent_id) DO UPDATE SET
                    model_id = excluded.model_id,
                    max_tokens = excluded.max_tokens,
                    temperature = excluded.temperature,
                    updated_at = excluded.updated_at
                """,
                (agent_id.upper(), model.model_id, max_tokens, temperature, utc_now_iso()),
            )
        return {"agent_id": agent_id.upper(), "model_id": model.model_id, "model_name": model.name}

    def get_agent_model(self, agent_id: str) -> tuple[ModelRecord, int, float] | None:
        with self.db.connect() as conn:
            row = conn.execute(
                """
                SELECT m.*, a.max_tokens, a.temperature
                FROM agent_model_assignments a
                JOIN models m ON m.model_id = a.model_id
                WHERE a.agent_id = ?
                """,
                (agent_id.upper(),),
            ).fetchone()
        if row is not None:
            return self._row_to_record(row), int(row["max_tokens"]), float(row["temperature"])

        models = self.list_models()
        if not models:
            return None
        loaded = [m for m in models if m.loaded]
        chosen = loaded[0] if loaded else models[0]
        return chosen, 512, 0.2

    def _row_to_record(self, row: Any) -> ModelRecord:
        return ModelRecord(
            model_id=row["model_id"],
            name=row["name"],
            file_path=row["file_path"],
            format=row["format"],
            architecture=row["architecture"],
            quantization=row["quantization"],
            context_length=int(row["context_length"]),
            estimated_ram_mb=int(row["estimated_ram_mb"]),
            file_size_bytes=int(row["file_size_bytes"]),
            sha256=row["sha256"],
            loaded=bool(row["loaded"]),
            health_status=row["health_status"],
            metadata=self.db.loads(row["metadata_json"], {}),
            registered_at=row["registered_at"],
            last_used_at=row["last_used_at"],
        )
