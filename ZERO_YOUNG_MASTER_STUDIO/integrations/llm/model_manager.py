"""High-level local AI model lifecycle, validation, Termux diagnostics, and inference manager."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.config import ZeroConfig
from core.resource_manager import ResourceManager
from integrations.llm.gguf_inspector import GgufFormatError, inspect_gguf_file
from integrations.llm.llama_cpp_backend import LlamaCppBackend
from integrations.llm.model_registry import ModelRegistry
from integrations.llm.types import InferenceRequest, InferenceResponse, ModelRecord
from memory.database import Database


class ModelManager:
    """Coordinates GGUF registration, loading/unloading, health checks, validation, and inference."""

    def __init__(self, config: ZeroConfig, db: Database) -> None:
        self.config = config
        self.db = db
        self.registry = ModelRegistry(db, config.models_dir)
        self.backend = LlamaCppBackend(config)
        self.resources = ResourceManager(config, db, self.registry)

    def get_android_termux_compatibility(self) -> dict[str, Any]:
        """Report Android/Termux compatibility constraints separately from host container assumptions."""
        res = self.resources.snapshot()
        arch = str(res.get("architecture") or "").lower()
        is_arm64 = arch in {"aarch64", "arm64"}
        return {
            "running_on_termux": bool(self.config.is_termux),
            "host_architecture": res.get("architecture"),
            "target_android_architecture": "aarch64 (ARM64)",
            "host_matches_android_arm64": bool(self.config.is_termux and is_arm64),
            "ram_available_mb": res.get("ram_available_mb"),
            "ram_total_mb": res.get("ram_total_mb"),
            "disk_free_gb": res.get("disk_free_gb"),
            "conservative_profile": {
                "single_model_mode": self.config.single_model_mode,
                "max_concurrent_agents": self.config.max_concurrent_agents,
                "max_ram_budget_mb": self.config.max_ram_mb,
                "default_context_size": self.config.default_context_size,
                "recommended_threads": res.get("recommended_threads"),
                "autoload_large_models": False,
            },
            "termux_build_notes": (
                "Install clang, cmake, git, and build llama.cpp with -DGGML_OPENMP=OFF on Android Termux "
                "or install llama-cli via Termux pkg if available; place Q4_K_M GGUF (<=4GB) in assets/models/."
            ),
        }

    def get_ai_status(self) -> dict[str, Any]:
        runtime = self.backend.get_runtime_status()
        models = self.registry.list_models()
        discovered = [str(p) for p in self.registry.discover_local_gguf()]
        loaded = [m.to_dict() for m in models if m.loaded]
        res_snap = self.resources.snapshot()
        return {
            "runtime": runtime,
            "models_registered": len(models),
            "models_loaded": len(loaded),
            "loaded_models": loaded,
            "discovered_unregistered_gguf": [
                p for p in discovered if p not in {m.file_path for m in models}
            ],
            "resources": res_snap,
            "android_termux": self.get_android_termux_compatibility(),
            "auto_download_enabled": False,
        }

    def load_model(self, model_ref: str) -> dict[str, Any]:
        model = self.registry.get_model(model_ref)
        path = Path(model.file_path)
        if not path.is_file():
            self.registry.set_loaded_state(model.model_id, loaded=False, health_status="MISSING_FILE")
            raise FileNotFoundError(f"Registered GGUF file missing on disk: {path}")

        decision = self.resources.prepare_for_model(model)
        if not decision.allowed:
            raise MemoryError(decision.reason)

        updated = self.registry.set_loaded_state(model.model_id, loaded=True, health_status="LOADED")
        self.db.record_log(
            level="INFO",
            component="LLM",
            message=f"Loaded model {updated.name} ({updated.model_id}), unloaded={decision.unloaded_models}",
        )
        return {
            "model": updated.to_dict(),
            "unloaded_previous": decision.unloaded_models,
            "recommended_threads": decision.recommended_threads,
        }

    def unload_model(self, model_ref: str | None = None) -> list[str]:
        unloaded: list[str] = []
        if model_ref:
            m = self.registry.get_model(model_ref)
            self.registry.set_loaded_state(m.model_id, loaded=False, health_status="VALIDATED")
            unloaded.append(m.model_id)
        else:
            for m in self.registry.list_models():
                if m.loaded:
                    self.registry.set_loaded_state(m.model_id, loaded=False, health_status="VALIDATED")
                    unloaded.append(m.model_id)
        return unloaded

    def health_check(self, model_ref: str) -> dict[str, Any]:
        model = self.registry.get_model(model_ref)
        path = Path(model.file_path)
        runtime = self.backend.get_runtime_status()
        file_ok = path.is_file()
        gguf_ok = False
        arch_supported = False
        has_weights = False
        error: str | None = None

        if file_ok:
            try:
                info = inspect_gguf_file(path)
                gguf_ok = True
                arch_supported = bool(info.get("architecture_supported", True))
                has_weights = bool(info.get("has_weights", False))
                if not arch_supported:
                    error = f"Unsupported model architecture: {info.get('architecture')}"
            except GgufFormatError as exc:
                error = str(exc)
        else:
            error = f"Model file missing: {path}"

        budget = self.resources.prepare_for_model(model) if file_ok and gguf_ok else None
        ram_ok = budget.allowed if budget else False
        if gguf_ok and arch_supported and not ram_ok and budget:
            error = budget.reason

        return {
            "model_id": model.model_id,
            "name": model.name,
            "file_exists": file_ok,
            "gguf_header_valid": gguf_ok,
            "architecture": model.architecture,
            "architecture_supported": arch_supported,
            "has_weights": has_weights,
            "ram_budget_ok": ram_ok,
            "runtime_available": runtime["available"],
            "runtime_mode": runtime["mode"],
            "runtime_version": runtime.get("runtime_version"),
            "loaded": model.loaded,
            "error": error,
        }

    def _preflight_validate(self, model_ref: str) -> tuple[ModelRecord | None, InferenceResponse | None, int]:
        """Distinguish missing executable, invalid GGUF, unsupported architecture, and RAM failure cleanly."""
        model = self.registry.get_model(model_ref)
        health = self.health_check(model.model_id)

        if not health["file_exists"] or not health["gguf_header_valid"]:
            err = health["error"] or "Invalid GGUF file."
            self.db.record_log(level="ERROR", component="LLM", message=f"[{model.model_id}] invalid_gguf_file: {err}")
            return model, InferenceResponse(
                ok=False,
                backend="llama.cpp",
                model_id=model.model_id,
                text="",
                unavailable=False,
                validation_status="invalid_gguf_file",
                failure_category="invalid_gguf_file",
                error=err,
            ), 1

        if not health["architecture_supported"]:
            err = health["error"] or f"Incompatible architecture: {model.architecture}"
            self.db.record_log(level="ERROR", component="LLM", message=f"[{model.model_id}] incompatible_architecture: {err}")
            return model, InferenceResponse(
                ok=False,
                backend="llama.cpp",
                model_id=model.model_id,
                text="",
                unavailable=False,
                validation_status="incompatible_architecture",
                failure_category="incompatible_architecture",
                error=err,
            ), 1

        if not health["runtime_available"]:
            err = "GGUF file validated, but llama.cpp executable/binding is missing or incompatible."
            self.db.record_log(level="WARNING", component="LLM", message=f"[{model.model_id}] missing_executable: {err}")
            return model, InferenceResponse(
                ok=False,
                backend="llama.cpp",
                model_id=model.model_id,
                text="",
                unavailable=True,
                validation_status="missing_executable",
                failure_category="missing_executable",
                error=err,
            ), 1

        try:
            load_info = self.load_model(model.model_id)
            return model, None, int(load_info["recommended_threads"])
        except MemoryError as exc:
            self.db.record_log(level="ERROR", component="LLM", message=f"[{model.model_id}] insufficient_ram: {exc}")
            return model, InferenceResponse(
                ok=False,
                backend="llama.cpp",
                model_id=model.model_id,
                text="",
                unavailable=True,
                validation_status="insufficient_ram",
                failure_category="insufficient_ram",
                error=str(exc),
            ), 1
        except FileNotFoundError as exc:
            return model, InferenceResponse(
                ok=False,
                backend="llama.cpp",
                model_id=model.model_id,
                text="",
                unavailable=False,
                validation_status="invalid_gguf_file",
                failure_category="invalid_gguf_file",
                error=str(exc),
            ), 1

    def infer_model(
        self,
        model_ref: str,
        prompt: str,
        system_prompt: str = "",
        max_tokens: int = 256,
        temperature: float = 0.2,
        context_length: int | None = None,
        threads: int | None = None,
        timeout_seconds: int | None = None,
    ) -> InferenceResponse:
        """Run explicit direct inference against a registered local GGUF model."""
        model, failure, rec_threads = self._preflight_validate(model_ref)
        if failure is not None or model is None:
            return failure  # type: ignore[return-value]

        req = InferenceRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            context_length=min(context_length or self.config.default_context_size, model.context_length),
            timeout_seconds=timeout_seconds or self.config.llm_timeout_seconds,
            threads=threads or rec_threads,
            model_id=model.model_id,
        )
        resp = self.backend.generate(Path(model.file_path), model.model_id, req, threads=req.threads)
        if not resp.ok:
            self.registry.set_loaded_state(model.model_id, loaded=False, health_status="ERROR")
            self.db.record_log(
                level="ERROR",
                component="LLM",
                message=f"[{model.model_id}] {resp.failure_category}: {resp.error}",
            )
        else:
            self.db.record_log(
                level="INFO",
                component="LLM",
                message=f"[{model.model_id}] inference ok ({resp.tokens_generated} tokens, {resp.duration_ms}ms)",
            )
        return resp

    def test_model(self, model_ref: str) -> InferenceResponse:
        """Verify model file, load it under resource limits, and run a genuine test prompt."""
        return self.infer_model(
            model_ref=model_ref,
            prompt='Reply with exact JSON: {"status": "ok"}',
            system_prompt="You are a concise verification assistant.",
            max_tokens=48,
            temperature=0.0,
            context_length=512,
            timeout_seconds=30,
        )

    def infer_for_agent(
        self,
        agent_id: str,
        request: InferenceRequest,
    ) -> InferenceResponse:
        """Run local llama.cpp inference for an agent, honoring resource and availability rules."""
        assigned: tuple[ModelRecord, int, float] | None = None
        if request.model_id:
            m = self.registry.get_model(request.model_id)
            assigned = (m, request.max_tokens, request.temperature)
        else:
            assigned = self.registry.get_agent_model(agent_id)

        if assigned is None:
            return InferenceResponse(
                ok=False,
                backend="llama.cpp",
                model_id=None,
                text="",
                unavailable=True,
                validation_status="missing_model",
                failure_category="missing_model",
                error="No GGUF model registered. Register one with: zero ai models register <PATH>",
            )

        model, default_tokens, default_temp = assigned
        return self.infer_model(
            model_ref=model.model_id,
            prompt=request.prompt,
            system_prompt=request.system_prompt,
            max_tokens=request.max_tokens or default_tokens,
            temperature=request.temperature if request.temperature is not None else default_temp,
            context_length=request.context_length,
            threads=request.threads,
            timeout_seconds=request.timeout_seconds,
        )
