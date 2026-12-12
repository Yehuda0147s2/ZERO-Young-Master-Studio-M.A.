"""Resource manager optimized for 12GB Android/Termux and local desktop constraints."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.config import ZeroConfig, read_system_resources
from integrations.llm.model_registry import ModelRegistry
from integrations.llm.types import ModelRecord
from memory.database import Database


@dataclass
class ResourceBudgetDecision:
    allowed: bool
    reason: str
    ram_available_mb: int | None
    estimated_required_mb: int
    recommended_threads: int
    unloaded_models: list[str]


class ResourceManager:
    """Monitors CPU/RAM/disk and enforces single-model & low-memory recovery policies."""

    def __init__(self, config: ZeroConfig, db: Database, registry: ModelRegistry) -> None:
        self.config = config
        self.db = db
        self.registry = registry

    def snapshot(self) -> dict[str, Any]:
        sys_res = read_system_resources(self.config.root_dir)
        loaded_models = [m for m in self.registry.list_models() if m.loaded]
        loaded_ram_mb = sum(m.estimated_ram_mb for m in loaded_models)
        cpu_cores = int(sys_res.get("cpu_cores") or 1)
        recommended_threads = max(1, min(4, cpu_cores // 2 or 1)) if self.config.is_termux else max(1, min(6, cpu_cores))

        ram_avail = sys_res.get("ram_available_mb")
        low_memory = isinstance(ram_avail, int) and ram_avail < 1536
        profile = self.config.device_profile
        safe_workers = 1 if (profile == "MOBILE" or low_memory or self.config.single_model_mode) else max(
            1, min(self.config.max_concurrent_agents, 3)
        )
        return {
            **sys_res,
            "device_profile": profile,
            "profile_policy": (
                "Conservative sequential single-model mode, 720p/15fps lightweight presets"
                if profile == "MOBILE"
                else "Desktop balanced concurrency, full 1080p/720p render & studio Three.js"
            ),
            "safe_concurrent_workers": safe_workers,
            "max_ram_budget_mb": self.config.max_ram_mb,
            "single_model_mode": self.config.single_model_mode,
            "max_concurrent_agents": self.config.max_concurrent_agents,
            "loaded_models": [m.model_id for m in loaded_models],
            "loaded_models_ram_mb": loaded_ram_mb,
            "recommended_threads": recommended_threads,
            "low_memory_pressure": low_memory,
        }

    def prepare_for_model(self, model: ModelRecord) -> ResourceBudgetDecision:
        """Enforce single-model loading and check available RAM before loading a model."""
        snap = self.snapshot()
        ram_avail = snap.get("ram_available_mb")
        threads = int(snap["recommended_threads"])

        if model.estimated_ram_mb > self.config.max_ram_mb:
            return ResourceBudgetDecision(
                allowed=False,
                reason=(
                    f"Model {model.name} estimates {model.estimated_ram_mb}MB RAM, exceeding "
                    f"configured budget ZERO_MAX_RAM_MB={self.config.max_ram_mb}MB."
                ),
                ram_available_mb=ram_avail if isinstance(ram_avail, int) else None,
                estimated_required_mb=model.estimated_ram_mb,
                recommended_threads=threads,
                unloaded_models=[],
            )

        unloaded: list[str] = []
        reclaimable_mb = 0
        if self.config.single_model_mode:
            for existing in self.registry.list_models():
                if existing.loaded and existing.model_id != model.model_id:
                    reclaimable_mb += existing.estimated_ram_mb

        effective_avail = (
            ram_avail + reclaimable_mb if isinstance(ram_avail, int) else None
        )
        if isinstance(effective_avail, int) and effective_avail < model.estimated_ram_mb + 256:
            return ResourceBudgetDecision(
                allowed=False,
                reason=(
                    f"Low available RAM ({ram_avail}MB) for {model.name} "
                    f"(needs ~{model.estimated_ram_mb}MB + 256MB headroom)."
                ),
                ram_available_mb=ram_avail if isinstance(ram_avail, int) else None,
                estimated_required_mb=model.estimated_ram_mb,
                recommended_threads=threads,
                unloaded_models=[],
            )

        if self.config.single_model_mode:
            for existing in self.registry.list_models():
                if existing.loaded and existing.model_id != model.model_id:
                    self.registry.set_loaded_state(existing.model_id, loaded=False)
                    unloaded.append(existing.model_id)

        return ResourceBudgetDecision(
            allowed=True,
            reason="Resource budget verified.",
            ram_available_mb=ram_avail if isinstance(ram_avail, int) else None,
            estimated_required_mb=model.estimated_ram_mb,
            recommended_threads=threads,
            unloaded_models=unloaded,
        )

    def recover_low_memory(self, keep_turns: int = 20) -> dict[str, Any]:
        """Unload all loaded models and trim older short-term conversation turns."""
        unloaded: list[str] = []
        for m in self.registry.list_models():
            if m.loaded:
                self.registry.set_loaded_state(m.model_id, loaded=False)
                unloaded.append(m.model_id)

        trimmed_turns = 0
        with self.db.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM conversation_memory").fetchone()
            total = int(row["cnt"]) if row else 0
            if total > keep_turns:
                conn.execute(
                    """
                    DELETE FROM conversation_memory
                    WHERE turn_id NOT IN (
                        SELECT turn_id FROM conversation_memory ORDER BY turn_id DESC LIMIT ?
                    )
                    """,
                    (keep_turns,),
                )
                trimmed_turns = total - keep_turns

        self.db.record_log(
            level="WARNING",
            component="RESOURCE",
            message=f"Low-memory recovery: unloaded={unloaded}, trimmed_turns={trimmed_turns}",
        )
        return {"unloaded_models": unloaded, "trimmed_conversation_turns": trimmed_turns}
