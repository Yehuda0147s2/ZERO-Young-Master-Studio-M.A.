"""Abstract AIProvider contract shared by Ollama (local & remote) and llama.cpp."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import threading
from typing import Any, Iterator

from integrations.llm.types import InferenceRequest, InferenceResponse


@dataclass(frozen=True)
class ModelCapabilities:
    """Declares what operations an AI provider supports."""

    chat: bool = True
    generate: bool = True
    stream: bool = False
    structured_json: bool = False
    tools: bool = False
    embeddings: bool = False
    inspect: bool = True
    pull: bool = False
    running_models: bool = False

    def to_dict(self) -> dict[str, bool]:
        return {
            "chat": self.chat,
            "generate": self.generate,
            "stream": self.stream,
            "structured_json": self.structured_json,
            "tools": self.tools,
            "embeddings": self.embeddings,
            "inspect": self.inspect,
            "pull": self.pull,
            "running_models": self.running_models,
        }


@dataclass(frozen=True)
class ProviderEndpointInfo:
    """Non-secret descriptor for an AI provider or endpoint."""

    provider_name: str
    endpoint_mode: str  # "local", "remote", "llama.cpp"
    base_url: str
    configured: bool
    experimental: bool = False
    recommended: bool = False
    verify_tls: bool = True
    auth_configured: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "endpoint_mode": self.endpoint_mode,
            "base_url": self.base_url,
            "configured": self.configured,
            "experimental": self.experimental,
            "recommended": self.recommended,
            "verify_tls": self.verify_tls,
            "auth_configured": self.auth_configured,
        }


@dataclass
class ProviderHealthReport:
    """Normalized health check report without exposing secrets."""

    provider_name: str
    endpoint_mode: str
    available: bool
    configured: bool
    base_url: str = ""
    version: str | None = None
    latency_ms: int = 0
    status_code: int | None = None
    failure_category: str | None = None
    error: str | None = None
    experimental: bool = False
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "endpoint_mode": self.endpoint_mode,
            "available": self.available,
            "configured": self.configured,
            "base_url": self.base_url,
            "version": self.version,
            "latency_ms": self.latency_ms,
            "status_code": self.status_code,
            "failure_category": self.failure_category,
            "error": self.error,
            "experimental": self.experimental,
            "details": self.details,
        }


class AIProvider(ABC):
    """Common provider contract so agents and ECHO stay decoupled from runtime backends."""

    provider_name: str
    endpoint_mode: str
    capabilities: ModelCapabilities

    @abstractmethod
    def endpoint_info(self) -> ProviderEndpointInfo:
        """Return safe non-secret endpoint metadata."""

    @abstractmethod
    def health_check(self, timeout_seconds: int = 5) -> ProviderHealthReport:
        """Check whether the provider is configured and reachable."""

    def is_available(self, timeout_seconds: int = 3) -> bool:
        return self.health_check(timeout_seconds=timeout_seconds).available

    @abstractmethod
    def list_models(self) -> dict[str, Any]:
        """List models available through this provider."""

    @abstractmethod
    def inspect_model(self, model_name: str) -> dict[str, Any]:
        """Inspect model metadata/capabilities."""

    def list_running_models(self) -> dict[str, Any]:
        """List currently loaded/running models when supported."""
        return {"ok": False, "provider": self.provider_name, "models": [], "error": "Not supported"}

    @abstractmethod
    def generate(
        self,
        model_name: str,
        request: InferenceRequest,
        *,
        format_schema: str | dict[str, Any] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> InferenceResponse:
        """Execute completion generation."""

    @abstractmethod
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
        """Execute structured chat completion."""

    def stream_chat(
        self,
        model_name: str,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 512,
        temperature: float = 0.2,
        context_length: int = 2048,
        timeout_seconds: int = 120,
        format_schema: str | dict[str, Any] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Stream chat tokens incrementally; defaults to yielding single non-streamed chunk."""
        resp = self.chat(
            model_name,
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            context_length=context_length,
            timeout_seconds=timeout_seconds,
            format_schema=format_schema,
            cancel_event=cancel_event,
        )
        yield {
            "done": True,
            "ok": resp.ok,
            "delta": resp.text,
            "text": resp.text,
            "error": resp.error,
            "failure_category": resp.failure_category,
            "response": resp,
        }

    def embeddings(
        self,
        model_name: str,
        texts: list[str],
        *,
        timeout_seconds: int = 60,
    ) -> dict[str, Any]:
        """Generate embedding vectors for texts if supported by provider."""
        return {
            "ok": False,
            "provider": self.provider_name,
            "model": model_name,
            "embeddings": [],
            "failure_category": "unsupported_capability",
            "error": f"Provider {self.provider_name} does not support embeddings.",
        }

    def unload_model(self, model_name: str | None = None) -> dict[str, Any]:
        """Attempt to unload model from memory if supported."""
        return {"ok": True, "unloaded": []}

    def cancel_active_requests(self) -> int:
        """Signal cancellation to active in-flight requests for this provider."""
        return 0
