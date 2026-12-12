"""Ollama AIProvider implementations for Local (experimental) and Remote (primary)."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import threading
import time
from typing import Any, Callable, Iterator

from core.config import detect_termux
from integrations.llm.types import InferenceRequest, InferenceResponse
from integrations.ollama.client import OllamaClient, OllamaClientError
from integrations.providers.base import (
    AIProvider,
    ModelCapabilities,
    ProviderEndpointInfo,
    ProviderHealthReport,
)
from integrations.providers.config import (
    OllamaEndpointConfig,
    SecretStore,
    SlidingWindowRateLimiter,
    redact_secret,
)


def _detect_ollama_binary() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found
    termux_bin = Path("/data/data/com.termux/files/usr/bin/ollama")
    if termux_bin.is_file() and os.access(termux_bin, os.X_OK):
        return str(termux_bin)
    return None


class OllamaProvider(AIProvider):
    """Shared Ollama AIProvider wrapper over OllamaClient."""

    provider_name = "ollama"
    capabilities = ModelCapabilities(
        chat=True,
        generate=True,
        stream=True,
        structured_json=True,
        tools=True,
        embeddings=True,
        inspect=True,
        pull=True,
        running_models=True,
    )

    def __init__(
        self,
        endpoint: OllamaEndpointConfig,
        *,
        endpoint_mode: str,
        is_remote: bool,
        token_provider: Callable[[], str | None] | None = None,
    ) -> None:
        self.endpoint = endpoint
        self.endpoint_mode = endpoint_mode
        self.is_remote = is_remote
        self._token_provider = token_provider
        self._rate_limiter = SlidingWindowRateLimiter(endpoint.rate_limit_rpm)
        self.client = OllamaClient(
            endpoint,
            is_remote=is_remote,
            token_provider=token_provider,
            rate_limiter=self._rate_limiter,
        )

    def endpoint_info(self) -> ProviderEndpointInfo:
        valid, norm_url, _, _ = self.client.validate_target()
        has_token = bool(self._token_provider and self._token_provider())
        return ProviderEndpointInfo(
            provider_name=self.provider_name,
            endpoint_mode=self.endpoint_mode,
            base_url=norm_url if valid else self.endpoint.base_url,
            configured=bool(self.endpoint.enabled and valid),
            experimental=bool(self.endpoint.experimental_android or (not self.is_remote and detect_termux())),
            recommended=self.is_remote,
            verify_tls=self.endpoint.verify_tls,
            auth_configured=has_token,
        )

    def health_check(self, timeout_seconds: int = 5) -> ProviderHealthReport:
        started = time.monotonic()
        if not self.endpoint.enabled:
            return ProviderHealthReport(
                provider_name=self.provider_name,
                endpoint_mode=self.endpoint_mode,
                available=False,
                configured=False,
                base_url=self.endpoint.base_url,
                failure_category="disabled",
                error=f"{self.endpoint_mode.title()} Ollama endpoint is disabled.",
                experimental=not self.is_remote,
            )

        valid, norm_url, err_msg, warnings = self.client.validate_target()
        if not valid:
            return ProviderHealthReport(
                provider_name=self.provider_name,
                endpoint_mode=self.endpoint_mode,
                available=False,
                configured=False,
                base_url=self.endpoint.base_url,
                failure_category="not_configured" if not self.endpoint.base_url else "invalid_endpoint",
                error=err_msg,
                experimental=not self.is_remote,
                details={"warnings": warnings},
            )

        try:
            ver = self.client.version(timeout_seconds=timeout_seconds)
            latency_ms = int((time.monotonic() - started) * 1000)
            details: dict[str, Any] = {
                "warnings": warnings,
                "verify_tls": self.endpoint.verify_tls,
                "auth_configured": bool(self._token_provider and self._token_provider()),
            }
            if not self.is_remote:
                details["ollama_binary"] = _detect_ollama_binary()
                details["termux_experimental"] = True
            return ProviderHealthReport(
                provider_name=self.provider_name,
                endpoint_mode=self.endpoint_mode,
                available=True,
                configured=True,
                base_url=norm_url,
                version=str(ver.get("version") or "unknown"),
                latency_ms=latency_ms,
                status_code=200,
                experimental=not self.is_remote,
                details=details,
            )
        except OllamaClientError as exc:
            latency_ms = int((time.monotonic() - started) * 1000)
            details = {"warnings": warnings}
            if not self.is_remote:
                details["ollama_binary"] = _detect_ollama_binary()
                details["termux_experimental"] = True
            return ProviderHealthReport(
                provider_name=self.provider_name,
                endpoint_mode=self.endpoint_mode,
                available=False,
                configured=True,
                base_url=norm_url,
                latency_ms=latency_ms,
                status_code=exc.status_code,
                failure_category=exc.category,
                error=exc.message,
                experimental=not self.is_remote,
                details=details,
            )

    def list_models(self) -> dict[str, Any]:
        try:
            data = self.client.tags()
            models = data.get("models", [])
            return {
                "ok": True,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "base_url": self.endpoint.base_url,
                "models": models if isinstance(models, list) else [],
            }
        except OllamaClientError as exc:
            return {
                "ok": False,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "base_url": self.endpoint.base_url,
                "models": [],
                "failure_category": exc.category,
                "error": exc.message,
            }

    def inspect_model(self, model_name: str) -> dict[str, Any]:
        try:
            data = self.client.show(model_name)
            return {
                "ok": True,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "model": model_name,
                "details": data,
            }
        except OllamaClientError as exc:
            return {
                "ok": False,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "model": model_name,
                "failure_category": exc.category,
                "error": exc.message,
            }

    def list_running_models(self) -> dict[str, Any]:
        try:
            data = self.client.ps()
            models = data.get("models", [])
            return {
                "ok": True,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "models": models if isinstance(models, list) else [],
            }
        except OllamaClientError as exc:
            return {
                "ok": False,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "models": [],
                "failure_category": exc.category,
                "error": exc.message,
            }

    def pull_model(
        self,
        model_name: str,
        *,
        approved: bool = False,
        timeout_seconds: int = 600,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        if not approved:
            return {
                "ok": False,
                "cancelled": True,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "model": model_name,
                "failure_category": "approval_required",
                "error": "Model pull cancelled: explicit user approval required.",
            }
        events: list[dict[str, Any]] = []
        try:
            for ev in self.client.pull(
                model_name,
                approved=True,
                timeout_seconds=timeout_seconds,
                cancel_event=cancel_event,
            ):
                events.append(ev)
            final_status = events[-1].get("status", "success") if events else "unknown"
            return {
                "ok": True,
                "cancelled": False,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "model": model_name,
                "status": final_status,
                "events_count": len(events),
            }
        except OllamaClientError as exc:
            return {
                "ok": False,
                "cancelled": exc.category in {"cancelled", "approval_required"},
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "model": model_name,
                "failure_category": exc.category,
                "error": exc.message,
            }

    def _build_options(
        self,
        *,
        max_tokens: int,
        temperature: float,
        context_length: int,
    ) -> dict[str, Any]:
        return {
            "num_predict": max(1, int(max_tokens)),
            "temperature": float(temperature),
            "num_ctx": max(256, int(context_length)),
        }

    def generate(
        self,
        model_name: str,
        request: InferenceRequest,
        *,
        format_schema: str | dict[str, Any] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> InferenceResponse:
        target_model = model_name or self.endpoint.default_model
        if not target_model:
            return InferenceResponse(
                ok=False,
                backend=f"ollama:{self.endpoint_mode}",
                model_id=None,
                text="",
                unavailable=True,
                validation_status="missing_model",
                failure_category="missing_model",
                error="No Ollama model specified or configured.",
            )

        started = time.monotonic()
        try:
            res = self.client.generate(
                target_model,
                request.prompt,
                system=request.system_prompt,
                options=self._build_options(
                    max_tokens=request.max_tokens,
                    temperature=request.temperature,
                    context_length=request.context_length,
                ),
                format_schema=format_schema,
                timeout_seconds=request.timeout_seconds or self.endpoint.timeout_seconds,
                cancel_event=cancel_event,
            )
            text = str(res.get("response", "")).strip()
            duration_ms = int((time.monotonic() - started) * 1000)
            tokens = int(res.get("eval_count") or max(1, len(text.split()))) if text else 0
            return InferenceResponse(
                ok=bool(text),
                backend=f"ollama:{self.endpoint_mode}",
                model_id=target_model,
                text=text,
                tokens_generated=tokens,
                duration_ms=duration_ms,
                validation_status="genuine_inference_ok" if text else "empty_response",
                failure_category=None if text else "empty_response",
                error=None if text else "Ollama /api/generate returned an empty response.",
                metadata={
                    "provider": self.provider_name,
                    "endpoint_mode": self.endpoint_mode,
                    "base_url": self.endpoint.base_url,
                    "done_reason": res.get("done_reason"),
                    "prompt_eval_count": res.get("prompt_eval_count"),
                },
            )
        except OllamaClientError as exc:
            return InferenceResponse(
                ok=False,
                backend=f"ollama:{self.endpoint_mode}",
                model_id=target_model,
                text="",
                duration_ms=int((time.monotonic() - started) * 1000),
                unavailable=exc.category in {"unreachable", "invalid_endpoint", "not_configured", "auth_failed", "tls_error"},
                validation_status=exc.category,
                failure_category=exc.category,
                error=redact_secret(exc.message),
                metadata={
                    "provider": self.provider_name,
                    "endpoint_mode": self.endpoint_mode,
                    "base_url": self.endpoint.base_url,
                },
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
        target_model = model_name or self.endpoint.default_model
        if not target_model:
            return InferenceResponse(
                ok=False,
                backend=f"ollama:{self.endpoint_mode}",
                model_id=None,
                text="",
                unavailable=True,
                validation_status="missing_model",
                failure_category="missing_model",
                error="No Ollama model specified or configured.",
            )

        started = time.monotonic()
        try:
            res = self.client.chat(
                target_model,
                messages,
                options=self._build_options(
                    max_tokens=max_tokens,
                    temperature=temperature,
                    context_length=context_length,
                ),
                tools=tools,
                format_schema=format_schema,
                timeout_seconds=timeout_seconds or self.endpoint.timeout_seconds,
                cancel_event=cancel_event,
            )
            msg = res.get("message") if isinstance(res.get("message"), dict) else {}
            text = str(msg.get("content", "")).strip()
            tool_calls = msg.get("tool_calls") if isinstance(msg.get("tool_calls"), list) else []
            ok = bool(text or tool_calls)
            duration_ms = int((time.monotonic() - started) * 1000)
            tokens = int(res.get("eval_count") or (max(1, len(text.split())) if text else 0))
            return InferenceResponse(
                ok=ok,
                backend=f"ollama:{self.endpoint_mode}",
                model_id=target_model,
                text=text,
                tokens_generated=tokens,
                duration_ms=duration_ms,
                validation_status="genuine_inference_ok" if ok else "empty_response",
                failure_category=None if ok else "empty_response",
                error=None if ok else "Ollama /api/chat returned an empty message.",
                metadata={
                    "provider": self.provider_name,
                    "endpoint_mode": self.endpoint_mode,
                    "base_url": self.endpoint.base_url,
                    "tool_calls": tool_calls,
                    "done_reason": res.get("done_reason"),
                },
            )
        except OllamaClientError as exc:
            return InferenceResponse(
                ok=False,
                backend=f"ollama:{self.endpoint_mode}",
                model_id=target_model,
                text="",
                duration_ms=int((time.monotonic() - started) * 1000),
                unavailable=exc.category in {"unreachable", "invalid_endpoint", "not_configured", "auth_failed", "tls_error"},
                validation_status=exc.category,
                failure_category=exc.category,
                error=redact_secret(exc.message),
                metadata={
                    "provider": self.provider_name,
                    "endpoint_mode": self.endpoint_mode,
                    "base_url": self.endpoint.base_url,
                },
            )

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
        target_model = model_name or self.endpoint.default_model
        if not target_model:
            yield {
                "done": True,
                "ok": False,
                "delta": "",
                "text": "",
                "failure_category": "missing_model",
                "error": "No Ollama model specified or configured.",
            }
            return

        started = time.monotonic()
        chunks: list[str] = []
        tokens = 0
        try:
            for ev in self.client.stream_chat(
                target_model,
                messages,
                options=self._build_options(
                    max_tokens=max_tokens,
                    temperature=temperature,
                    context_length=context_length,
                ),
                format_schema=format_schema,
                timeout_seconds=timeout_seconds or self.endpoint.timeout_seconds,
                cancel_event=cancel_event,
            ):
                msg = ev.get("message") if isinstance(ev.get("message"), dict) else {}
                delta = str(msg.get("content", ""))
                if delta:
                    chunks.append(delta)
                done = bool(ev.get("done", False))
                if done:
                    tokens = int(ev.get("eval_count") or max(1, len("".join(chunks).split())))
                    full_text = "".join(chunks).strip()
                    yield {
                        "done": True,
                        "ok": bool(full_text),
                        "delta": delta,
                        "text": full_text,
                        "tokens_generated": tokens,
                        "duration_ms": int((time.monotonic() - started) * 1000),
                    }
                    return
                elif delta:
                    yield {"done": False, "ok": True, "delta": delta}
        except OllamaClientError as exc:
            yield {
                "done": True,
                "ok": False,
                "delta": "",
                "text": "".join(chunks),
                "failure_category": exc.category,
                "error": redact_secret(exc.message),
            }

    def embeddings(
        self,
        model_name: str,
        texts: list[str],
        *,
        timeout_seconds: int = 60,
    ) -> dict[str, Any]:
        target_model = model_name or self.endpoint.default_model
        if not target_model:
            return {
                "ok": False,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "model": None,
                "embeddings": [],
                "failure_category": "missing_model",
                "error": "No embedding model specified or configured.",
            }
        try:
            res = self.client.embed(target_model, texts, timeout_seconds=timeout_seconds)
            return {
                "ok": True,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "model": res.get("model", target_model),
                "embeddings": res.get("embeddings", []),
            }
        except OllamaClientError as exc:
            return {
                "ok": False,
                "provider": self.provider_name,
                "endpoint_mode": self.endpoint_mode,
                "model": target_model,
                "embeddings": [],
                "failure_category": exc.category,
                "error": redact_secret(exc.message),
            }

    def unload_model(self, model_name: str | None = None) -> dict[str, Any]:
        if not model_name:
            running = self.list_running_models()
            names = [
                str(m.get("name") or m.get("model"))
                for m in running.get("models", [])
                if isinstance(m, dict) and (m.get("name") or m.get("model"))
            ]
        else:
            names = [model_name]

        unloaded: list[str] = []
        for name in names:
            try:
                self.client.unload(name)
                unloaded.append(name)
            except OllamaClientError:
                pass
        return {"ok": True, "unloaded": unloaded}

    def cancel_active_requests(self) -> int:
        return self.client.cancel_active_requests()


class LocalOllamaProvider(OllamaProvider):
    """Local Ollama provider targeting 127.0.0.1:11434 (experimental on Android/Termux)."""

    def __init__(self, endpoint: OllamaEndpointConfig) -> None:
        super().__init__(
            endpoint,
            endpoint_mode="local",
            is_remote=False,
            token_provider=None,
        )


class RemoteOllamaProvider(OllamaProvider):
    """Remote Ollama provider connecting over private network / VPN / TLS reverse proxy."""

    def __init__(self, endpoint: OllamaEndpointConfig, secret_store: SecretStore) -> None:
        self.secret_store = secret_store
        super().__init__(
            endpoint,
            endpoint_mode="remote",
            is_remote=True,
            token_provider=lambda: self.secret_store.get_remote_token()[0],
        )
