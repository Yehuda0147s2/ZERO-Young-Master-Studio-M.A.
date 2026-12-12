"""AIProvider adapter wrapping ZERO's existing local llama.cpp engine."""

from __future__ import annotations

import threading
from typing import Any

from integrations.llm.model_manager import ModelManager
from integrations.llm.types import InferenceRequest, InferenceResponse
from integrations.providers.base import (
    AIProvider,
    ModelCapabilities,
    ProviderEndpointInfo,
    ProviderHealthReport,
)


class LlamaCppProvider(AIProvider):
    """Independent local llama.cpp GGUF inference provider implementing AIProvider."""

    provider_name = "llama.cpp"
    endpoint_mode = "llama.cpp"
    capabilities = ModelCapabilities(
        chat=True,
        generate=True,
        stream=False,
        structured_json=True,
        tools=False,
        embeddings=False,
        inspect=True,
        pull=False,
        running_models=True,
    )

    def __init__(self, model_manager: ModelManager) -> None:
        self.models = model_manager

    def endpoint_info(self) -> ProviderEndpointInfo:
        rt = self.models.backend.get_runtime_status()
        return ProviderEndpointInfo(
            provider_name=self.provider_name,
            endpoint_mode=self.endpoint_mode,
            base_url=str(rt.get("binary_path") or "local-gguf"),
            configured=bool(rt.get("available")),
            experimental=False,
            recommended=False,
            verify_tls=True,
            auth_configured=False,
        )

    def health_check(self, timeout_seconds: int = 5) -> ProviderHealthReport:
        rt = self.models.backend.get_runtime_status()
        available = bool(rt.get("available"))
        return ProviderHealthReport(
            provider_name=self.provider_name,
            endpoint_mode=self.endpoint_mode,
            available=available,
            configured=available or len(self.models.registry.list_models()) > 0,
            base_url=str(rt.get("binary_path") or ""),
            version=str(rt.get("runtime_version")) if rt.get("runtime_version") else None,
            failure_category=None if available else "missing_executable",
            error=None if available else str(rt.get("compatibility_error") or "llama.cpp runtime unavailable"),
            details={
                "mode": rt.get("mode"),
                "models_registered": len(self.models.registry.list_models()),
                "hardware_acceleration": rt.get("hardware_acceleration"),
            },
        )

    def list_models(self) -> dict[str, Any]:
        models = [m.to_dict() for m in self.models.registry.list_models()]
        return {
            "ok": True,
            "provider": self.provider_name,
            "endpoint_mode": self.endpoint_mode,
            "models": models,
        }

    def inspect_model(self, model_name: str) -> dict[str, Any]:
        model = self.models.registry.get_model(model_name)
        health = self.models.health_check(model.model_id)
        return {
            "ok": True,
            "provider": self.provider_name,
            "model": model.to_dict(),
            "health": health,
        }

    def list_running_models(self) -> dict[str, Any]:
        loaded = [m.to_dict() for m in self.models.registry.list_models() if m.loaded]
        return {
            "ok": True,
            "provider": self.provider_name,
            "models": loaded,
        }

    def generate(
        self,
        model_name: str,
        request: InferenceRequest,
        *,
        format_schema: str | dict[str, Any] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> InferenceResponse:
        if cancel_event is not None and cancel_event.is_set():
            return InferenceResponse(
                ok=False,
                backend=self.provider_name,
                model_id=model_name,
                text="",
                validation_status="cancelled",
                failure_category="cancelled",
                error="Inference request cancelled before start.",
            )
        target_ref = model_name or (request.model_id or "")
        if not target_ref:
            models = self.models.registry.list_models()
            if not models:
                return InferenceResponse(
                    ok=False,
                    backend=self.provider_name,
                    model_id=None,
                    text="",
                    unavailable=True,
                    validation_status="missing_model",
                    failure_category="missing_model",
                    error="No GGUF model registered for llama.cpp.",
                )
            target_ref = models[0].model_id
        return self.models.infer_model(
            model_ref=target_ref,
            prompt=request.prompt,
            system_prompt=request.system_prompt,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
            context_length=request.context_length,
            threads=request.threads,
            timeout_seconds=request.timeout_seconds,
        )

    def chat(
        self,
        model_name: str,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 512,
        temperature: float = 0.2,
        context_length: int = 2048,
        timeout_seconds: int = 120,
        tools: list[dict[str, Any]] | None = None,
        format_schema: str | dict[str, Any] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> InferenceResponse:
        system_parts = [str(m.get("content", "")) for m in messages if m.get("role") == "system"]
        conv_parts = [
            f"{str(m.get('role', 'user')).title()}: {str(m.get('content', ''))}"
            for m in messages
            if m.get("role") != "system"
        ]
        req = InferenceRequest(
            prompt="\n\n".join(conv_parts).strip(),
            system_prompt="\n".join(system_parts).strip(),
            max_tokens=max_tokens,
            temperature=temperature,
            context_length=context_length,
            timeout_seconds=timeout_seconds,
            model_id=model_name or None,
        )
        return self.generate(model_name, req, format_schema=format_schema, cancel_event=cancel_event)

    def unload_model(self, model_name: str | None = None) -> dict[str, Any]:
        unloaded = self.models.unload_model(model_name)
        return {"ok": True, "unloaded": unloaded}
