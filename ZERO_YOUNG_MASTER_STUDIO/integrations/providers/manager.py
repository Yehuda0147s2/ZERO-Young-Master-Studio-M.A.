"""Unified ProviderManager routing agents and ECHO across Remote Ollama, Local Ollama, and llama.cpp."""

from __future__ import annotations

import shutil
import threading
from typing import Any

from core.config import ZeroConfig, detect_termux, read_system_resources
from integrations.llm.model_manager import ModelManager
from integrations.llm.types import InferenceRequest, InferenceResponse
from integrations.ollama.providers import LocalOllamaProvider, RemoteOllamaProvider
from integrations.providers.base import AIProvider, ProviderHealthReport
from integrations.providers.config import (
    ProviderConfiguration,
    SecretStore,
    VALID_ENDPOINT_MODES,
    VALID_PROVIDERS,
    VALID_SELECTION_MODES,
    load_provider_configuration,
    redact_secret,
    save_provider_configuration,
    validate_ollama_url,
)
from integrations.providers.health_monitor import ProviderHealthMonitor
from integrations.providers.llama_cpp_provider import LlamaCppProvider
from memory.database import Database


class ProviderManager:
    """Selects, configures, monitors, and executes AI providers for ZERO."""

    def __init__(
        self,
        config: ZeroConfig,
        db: Database,
        model_manager: ModelManager,
    ) -> None:
        self.config = config
        self.db = db
        self.models = model_manager
        self.secret_store = SecretStore(config.root_dir)
        self.provider_config: ProviderConfiguration = load_provider_configuration(config.root_dir)
        self.health_monitor = ProviderHealthMonitor(db)
        self._inference_lock = threading.Lock()
        self._active_ollama_model: dict[str, str] = {}

        self.local_ollama = LocalOllamaProvider(self.provider_config.ollama.local)
        self.remote_ollama = RemoteOllamaProvider(
            self.provider_config.ollama.remote,
            self.secret_store,
        )
        self.llama_cpp = LlamaCppProvider(model_manager)

    def reload_configuration(self) -> ProviderConfiguration:
        self.provider_config = load_provider_configuration(self.config.root_dir)
        self.local_ollama = LocalOllamaProvider(self.provider_config.ollama.local)
        self.remote_ollama = RemoteOllamaProvider(
            self.provider_config.ollama.remote,
            self.secret_store,
        )
        return self.provider_config

    def save_configuration(self) -> None:
        save_provider_configuration(self.config.root_dir, self.provider_config)
        self.reload_configuration()

    def set_provider(
        self,
        provider_name: str,
        *,
        fallback_provider: str | None = None,
    ) -> dict[str, Any]:
        norm = provider_name.strip().lower()
        if norm in {"local-ollama", "ollama-local"}:
            self.provider_config.provider = "ollama"
            self.provider_config.ollama.active_endpoint = "local"
            self.provider_config.ollama.selection_mode = "local"
        elif norm in {"remote-ollama", "ollama-remote"}:
            self.provider_config.provider = "ollama"
            self.provider_config.ollama.active_endpoint = "remote"
            self.provider_config.ollama.selection_mode = "remote"
        elif norm in VALID_PROVIDERS:
            self.provider_config.provider = norm
        else:
            raise ValueError(f"Unsupported provider {provider_name!r}. Choose from: ollama, llama.cpp")

        if fallback_provider is not None:
            fb = fallback_provider.strip().lower()
            if fb in {"none", ""}:
                self.provider_config.fallback_provider = None
            elif fb in VALID_PROVIDERS:
                self.provider_config.fallback_provider = fb
            else:
                raise ValueError(f"Unsupported fallback provider: {fallback_provider!r}")

        self.save_configuration()
        return self.get_provider_status(probe_network=False)

    def configure_ollama_endpoint(
        self,
        *,
        mode: str = "remote",
        base_url: str | None = None,
        token: str | None = None,
        clear_token: bool = False,
        default_model: str | None = None,
        embedding_model: str | None = None,
        verify_tls: bool | None = None,
        timeout_seconds: int | None = None,
        selection_mode: str | None = None,
        fallback_enabled: bool | None = None,
        fallback_endpoint: str | None = None,
        allow_insecure_http: bool | None = None,
        allow_public_remote: bool | None = None,
    ) -> dict[str, Any]:
        ep_mode = mode.strip().lower()
        if ep_mode not in VALID_ENDPOINT_MODES:
            raise ValueError(f"Invalid Ollama endpoint mode {mode!r}; expected 'local' or 'remote'.")

        ep = self.provider_config.ollama.remote if ep_mode == "remote" else self.provider_config.ollama.local

        if clear_token and ep_mode == "remote":
            self.secret_store.clear_remote_token()
        if token is not None and ep_mode == "remote":
            self.secret_store.set_remote_token(token)

        auth_ok = self.secret_store.has_remote_token() if ep_mode == "remote" else False
        eff_allow_http = ep.allow_insecure_http if allow_insecure_http is None else bool(allow_insecure_http)
        eff_allow_pub = ep.allow_public_remote if allow_public_remote is None else bool(allow_public_remote)

        warnings: list[str] = []
        if base_url is not None:
            res = validate_ollama_url(
                base_url,
                is_remote=(ep_mode == "remote"),
                auth_configured=auth_ok,
                allow_insecure_http_remote=eff_allow_http,
                allow_public_remote=eff_allow_pub,
            )
            if not res.valid:
                raise ValueError(res.error or f"Invalid Ollama URL: {base_url}")
            ep.base_url = res.normalized_url
            warnings.extend(res.warnings)

        if allow_insecure_http is not None:
            ep.allow_insecure_http = bool(allow_insecure_http)
        if allow_public_remote is not None:
            ep.allow_public_remote = bool(allow_public_remote)
        if default_model is not None:
            ep.default_model = default_model.strip()
        if embedding_model is not None:
            self.provider_config.ollama.embedding_model = embedding_model.strip()
        if verify_tls is not None:
            ep.verify_tls = bool(verify_tls)
        if timeout_seconds is not None:
            ep.timeout_seconds = max(5, int(timeout_seconds))
        if selection_mode is not None:
            sm = selection_mode.strip().lower()
            if sm not in VALID_SELECTION_MODES:
                raise ValueError(f"Invalid selection mode: {selection_mode!r}")
            self.provider_config.ollama.selection_mode = sm
        if fallback_enabled is not None:
            self.provider_config.ollama.fallback_enabled = bool(fallback_enabled)
        if fallback_endpoint is not None:
            fb_ep = fallback_endpoint.strip().lower()
            if fb_ep in {"none", ""}:
                self.provider_config.ollama.fallback_endpoint = None
            elif fb_ep in VALID_ENDPOINT_MODES:
                self.provider_config.ollama.fallback_endpoint = fb_ep
            else:
                raise ValueError(f"Invalid fallback endpoint: {fallback_endpoint!r}")

        self.provider_config.ollama.active_endpoint = ep_mode
        self.save_configuration()
        return {
            "configured": True,
            "endpoint_mode": ep_mode,
            "warnings": warnings,
            "config": self.provider_config.to_safe_dict(self.secret_store),
        }

    def get_ollama_provider(self, endpoint_mode: str | None = None) -> AIProvider:
        target = (endpoint_mode or self.provider_config.ollama.active_endpoint).strip().lower()
        if target == "local":
            return self.local_ollama
        return self.remote_ollama

    def _ordered_providers_for(self, agent_id: str | None = None) -> list[tuple[AIProvider, str | None]]:
        """Return candidate providers according to explicit mode; never silently fall back unless enabled."""
        cfg = self.provider_config
        preferred = cfg.agent_providers.get(agent_id.upper(), cfg.provider) if agent_id else cfg.provider
        if preferred == "llama.cpp":
            candidates: list[tuple[AIProvider, str | None]] = [(self.llama_cpp, None)]
            if cfg.fallback_provider == "ollama":
                candidates.append(
                    (self.get_ollama_provider(), cfg.ollama.remote.default_model or cfg.ollama.local.default_model or None)
                )
            return candidates

        # Ollama primary path
        sel = cfg.ollama.selection_mode
        active_ep = sel if sel in {"local", "remote"} else cfg.ollama.active_endpoint
        primary_ep = self.get_ollama_provider(active_ep)
        primary_model = (
            cfg.ollama.local.default_model if active_ep == "local" else cfg.ollama.remote.default_model
        ) or None
        candidates = [(primary_ep, primary_model)]

        # Explicit configured fallback endpoint only (never silent unexpected fallback)
        if cfg.ollama.fallback_enabled:
            fb_ep = cfg.ollama.fallback_endpoint or ("local" if active_ep == "remote" else "remote")
            if fb_ep != active_ep:
                fb_prov = self.get_ollama_provider(fb_ep)
                fb_model = (
                    cfg.ollama.local.default_model if fb_ep == "local" else cfg.ollama.remote.default_model
                ) or None
                candidates.append((fb_prov, fb_model))

        if cfg.fallback_provider == "llama.cpp":
            candidates.append((self.llama_cpp, None))

        return candidates

    def resolve_active_provider(self, agent_id: str | None = None) -> AIProvider:
        candidates = self._ordered_providers_for(agent_id)
        if len(candidates) == 1:
            return candidates[0][0]
        for prov, _ in candidates:
            report = self.health_monitor.check_provider(prov, timeout_seconds=3, record_event=False)
            if report.available:
                return prov
        return candidates[0][0]

    def _resolve_ollama_model_name(
        self,
        provider: AIProvider,
        explicit_model: str | None = None,
    ) -> str | None:
        if explicit_model:
            return explicit_model
        if provider.endpoint_mode == "local" and self.provider_config.ollama.local.default_model:
            return self.provider_config.ollama.local.default_model
        if provider.endpoint_mode == "remote" and self.provider_config.ollama.remote.default_model:
            return self.provider_config.ollama.remote.default_model
        tags = provider.list_models()
        if tags.get("ok") and tags.get("models"):
            first = tags["models"][0]
            if isinstance(first, dict):
                return str(first.get("name") or first.get("model") or "") or None
        return None

    def _enforce_single_ollama_model(self, provider: AIProvider, next_model: str) -> None:
        if not self.provider_config.sequential_inference and not self.config.single_model_mode:
            return
        prev = self._active_ollama_model.get(provider.endpoint_mode)
        if prev and prev != next_model:
            provider.unload_model(prev)
        self._active_ollama_model[provider.endpoint_mode] = next_model

    def infer_for_agent(
        self,
        agent_id: str,
        request: InferenceRequest,
        *,
        tools: list[dict[str, Any]] | None = None,
        format_schema: str | dict[str, Any] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> InferenceResponse:
        """Execute inference for an agent using sequential lock and configured provider rules."""
        candidates = self._ordered_providers_for(agent_id)

        def _run() -> InferenceResponse:
            last_resp: InferenceResponse | None = None
            for idx, (provider, default_model) in enumerate(candidates):
                if provider.provider_name == "llama.cpp":
                    resp = self.models.infer_for_agent(agent_id, request)
                else:
                    target_model = self._resolve_ollama_model_name(
                        provider,
                        explicit_model=request.model_id or default_model,
                    )
                    if not target_model:
                        # Check health first so unreachable/unconfigured error is surfaced instead of missing_model
                        health = self.health_monitor.check_provider(provider, timeout_seconds=3, record_event=False)
                        if not health.available:
                            resp = InferenceResponse(
                                ok=False,
                                backend=f"{provider.provider_name}:{provider.endpoint_mode}",
                                model_id=None,
                                text="",
                                unavailable=True,
                                validation_status=health.failure_category or "unreachable",
                                failure_category=health.failure_category or "unreachable",
                                error=health.error or "Ollama endpoint unreachable.",
                            )
                        else:
                            resp = InferenceResponse(
                                ok=False,
                                backend=f"{provider.provider_name}:{provider.endpoint_mode}",
                                model_id=None,
                                text="",
                                unavailable=True,
                                validation_status="missing_model",
                                failure_category="missing_model",
                                error="No Ollama model available on endpoint.",
                            )
                    else:
                        self._enforce_single_ollama_model(provider, target_model)
                        messages: list[dict[str, Any]] = []
                        if request.system_prompt.strip():
                            messages.append({"role": "system", "content": request.system_prompt.strip()})
                        messages.append({"role": "user", "content": request.prompt.strip()})
                        resp = provider.chat(
                            target_model,
                            messages,
                            max_tokens=request.max_tokens,
                            temperature=request.temperature,
                            context_length=request.context_length,
                            timeout_seconds=request.timeout_seconds,
                            tools=tools,
                            format_schema=format_schema,
                            cancel_event=cancel_event,
                        )
                if resp.ok:
                    return resp
                last_resp = resp
                # Only continue to next candidate if explicitly configured fallback exists and failure is endpoint availability
                if idx + 1 >= len(candidates) or not resp.unavailable:
                    return resp
            return last_resp or InferenceResponse(
                ok=False,
                backend=self.provider_config.provider,
                model_id=None,
                text="",
                unavailable=True,
                validation_status="provider_unavailable",
                failure_category="provider_unavailable",
                error="No configured AI provider was available.",
            )

        if self.provider_config.sequential_inference:
            with self._inference_lock:
                return _run()
        return _run()

    def embed_texts(
        self,
        texts: list[str],
        *,
        model_name: str | None = None,
        endpoint_mode: str | None = None,
    ) -> dict[str, Any]:
        provider = self.get_ollama_provider(endpoint_mode)
        target_model = (
            (model_name or "").strip()
            or self.provider_config.ollama.embedding_model
            or self._resolve_ollama_model_name(provider)
        )
        if not target_model:
            health = self.health_monitor.check_provider(provider, timeout_seconds=3, record_event=False)
            return {
                "ok": False,
                "provider": provider.provider_name,
                "endpoint_mode": provider.endpoint_mode,
                "model": None,
                "embeddings": [],
                "failure_category": health.failure_category or "missing_model",
                "error": health.error or "No embedding model configured or available on Ollama.",
            }
        return provider.embeddings(target_model, texts)

    def detect_runtime_capabilities(self, probe_network: bool = True) -> dict[str, Any]:
        """Inspect host/Android capabilities, local binary, remote Ollama reachability, and llama.cpp."""
        res = read_system_resources(self.config.root_dir)
        is_termux = detect_termux()
        ollama_bin = shutil.which("ollama")
        llama_rt = self.models.backend.get_runtime_status()

        local_health = (
            self.health_monitor.check_provider(self.local_ollama, timeout_seconds=2, record_event=False)
            if probe_network
            else ProviderHealthReport(
                provider_name="ollama",
                endpoint_mode="local",
                available=False,
                configured=bool(self.provider_config.ollama.local.base_url),
                base_url=self.provider_config.ollama.local.base_url,
                experimental=True,
                error="Network probe skipped",
            )
        )
        remote_health = (
            self.health_monitor.check_provider(self.remote_ollama, timeout_seconds=3, record_event=False)
            if probe_network
            else ProviderHealthReport(
                provider_name="ollama",
                endpoint_mode="remote",
                available=False,
                configured=bool(self.provider_config.ollama.remote.base_url),
                base_url=self.provider_config.ollama.remote.base_url,
                error="Network probe skipped",
            )
        )

        return {
            "platform": res.get("platform"),
            "architecture": res.get("architecture"),
            "is_termux": is_termux,
            "is_android_arm64": res.get("is_android_arm64"),
            "cpu_cores": res.get("cpu_cores"),
            "ram_total_mb": res.get("ram_total_mb"),
            "ram_available_mb": res.get("ram_available_mb"),
            "disk_free_gb": res.get("disk_free_gb"),
            "local_ollama_binary": ollama_bin,
            "local_ollama_experimental": True,
            "local_ollama_api_available": local_health.available,
            "remote_ollama_configured": bool(self.provider_config.ollama.remote.base_url),
            "remote_ollama_reachable": remote_health.available,
            "llama_cpp_available": bool(llama_rt.get("available")),
            "android_official_support_note": (
                "Official Ollama binaries currently target Linux, macOS, and Windows; "
                "Local Ollama on Android/Termux is experimental. Remote Ollama over private network "
                "(LAN/Tailscale/WireGuard) is the recommended primary runtime on Android."
            ),
        }

    def get_provider_status(self, probe_network: bool = True) -> dict[str, Any]:
        llama_health = self.health_monitor.check_provider(self.llama_cpp, timeout_seconds=2, record_event=False)
        if probe_network:
            local_health = self.health_monitor.check_provider(self.local_ollama, timeout_seconds=2, record_event=True)
            remote_health = self.health_monitor.check_provider(self.remote_ollama, timeout_seconds=3, record_event=True)
        else:
            local_health = ProviderHealthReport(
                provider_name="ollama",
                endpoint_mode="local",
                available=False,
                configured=bool(self.provider_config.ollama.local.base_url),
                base_url=self.provider_config.ollama.local.base_url,
                experimental=True,
                error="Probe skipped",
            )
            remote_health = ProviderHealthReport(
                provider_name="ollama",
                endpoint_mode="remote",
                available=False,
                configured=bool(self.provider_config.ollama.remote.base_url),
                base_url=self.provider_config.ollama.remote.base_url,
                error="Probe skipped",
            )

        active_provider = self.provider_config.provider
        active_endpoint = (
            self.provider_config.ollama.active_endpoint
            if active_provider == "ollama"
            else "llama.cpp"
        )
        return {
            "active_provider": active_provider,
            "active_endpoint": active_endpoint,
            "selection_mode": self.provider_config.ollama.selection_mode,
            "fallback_enabled": self.provider_config.ollama.fallback_enabled,
            "fallback_endpoint": self.provider_config.ollama.fallback_endpoint,
            "fallback_provider": self.provider_config.fallback_provider,
            "sequential_inference": self.provider_config.sequential_inference,
            "configuration": self.provider_config.to_safe_dict(self.secret_store),
            "providers": {
                "ollama_remote": {
                    **remote_health.to_dict(),
                    "capabilities": self.remote_ollama.capabilities.to_dict(),
                    "recommended": True,
                },
                "ollama_local": {
                    **local_health.to_dict(),
                    "capabilities": self.local_ollama.capabilities.to_dict(),
                    "experimental": True,
                },
                "llama.cpp": {
                    **llama_health.to_dict(),
                    "capabilities": self.llama_cpp.capabilities.to_dict(),
                },
            },
            "capabilities": self.detect_runtime_capabilities(probe_network=probe_network),
        }

    def list_available_providers(self) -> list[dict[str, Any]]:
        status = self.get_provider_status(probe_network=True)
        cfg = self.provider_config
        return [
            {
                "id": "ollama",
                "name": "Ollama (Dual: Remote + Local)",
                "active": cfg.provider == "ollama",
                "active_endpoint": cfg.ollama.active_endpoint,
                "remote_available": status["providers"]["ollama_remote"]["available"],
                "local_available": status["providers"]["ollama_local"]["available"],
                "recommended_for_android": "remote",
            },
            {
                "id": "llama.cpp",
                "name": "llama.cpp (Local GGUF)",
                "active": cfg.provider == "llama.cpp",
                "available": status["providers"]["llama.cpp"]["available"],
                "models_registered": len(self.models.registry.list_models()),
            },
        ]
