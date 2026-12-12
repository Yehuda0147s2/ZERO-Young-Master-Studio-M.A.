"""Shared dataclasses for local LLM inference and model registry."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModelRecord:
    model_id: str
    name: str
    file_path: str
    format: str
    architecture: str
    quantization: str
    context_length: int
    estimated_ram_mb: int
    file_size_bytes: int
    sha256: str
    loaded: bool
    health_status: str
    metadata: dict[str, Any]
    registered_at: str
    last_used_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "name": self.name,
            "file_path": self.file_path,
            "format": self.format,
            "architecture": self.architecture,
            "quantization": self.quantization,
            "context_length": self.context_length,
            "estimated_ram_mb": self.estimated_ram_mb,
            "file_size_bytes": self.file_size_bytes,
            "sha256": self.sha256,
            "loaded": self.loaded,
            "health_status": self.health_status,
            "metadata": self.metadata,
            "registered_at": self.registered_at,
            "last_used_at": self.last_used_at,
        }


@dataclass
class InferenceRequest:
    prompt: str
    system_prompt: str = ""
    max_tokens: int = 512
    temperature: float = 0.2
    context_length: int = 2048
    timeout_seconds: int = 60
    threads: int | None = None
    model_id: str | None = None


@dataclass
class InferenceResponse:
    ok: bool
    backend: str
    model_id: str | None
    text: str
    tokens_generated: int = 0
    duration_ms: int = 0
    unavailable: bool = False
    validation_status: str = "unknown"
    failure_category: str | None = None
    ram_usage: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "backend": self.backend,
            "model_id": self.model_id,
            "text": self.text,
            "tokens_generated": self.tokens_generated,
            "duration_ms": self.duration_ms,
            "unavailable": self.unavailable,
            "validation_status": self.validation_status,
            "failure_category": self.failure_category,
            "ram_usage": self.ram_usage,
            "error": self.error,
            "metadata": self.metadata,
        }
