"""Provider configuration, URL security validation, sliding rate limiter, and secret storage."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, field
import ipaddress
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any
from urllib.parse import urlparse


VALID_PROVIDERS = ("ollama", "llama.cpp")
VALID_OLLAMA_DEPLOYMENTS = ("local", "remote", "both")
VALID_ENDPOINT_MODES = ("local", "remote")
VALID_SELECTION_MODES = ("preferred", "manual", "local", "remote")

_LINK_LOCAL_V4 = ipaddress.ip_network("169.254.0.0/16")
_TAILSCALE_CGNAT_V4 = ipaddress.ip_network("100.64.0.0/10")
_SENSITIVE_KEY_PARTS = ("token", "secret", "password", "authorization", "api_key", "apikey")


def redact_secret(text: str, extra_secrets: list[str] | None = None) -> str:
    """Mask bearer tokens, basic credentials, URL userinfo, and known secrets from strings."""
    if not text:
        return text
    cleaned = re.sub(
        r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,;\"']+",
        r"\1[REDACTED]",
        text,
    )
    cleaned = re.sub(
        r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{6,}",
        r"\1[REDACTED]",
        cleaned,
    )
    cleaned = re.sub(
        r"(https?://)([^:@/\s]+):([^@/\s]+)@",
        r"\1[REDACTED]:[REDACTED]@",
        cleaned,
    )
    if extra_secrets:
        for secret in extra_secrets:
            if secret and len(secret) >= 4:
                cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned


def redact_dict(value: Any, extra_secrets: list[str] | None = None) -> Any:
    """Recursively redact sensitive fields from dicts and lists before logging or printing."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            key_low = str(k).lower()
            if any(part in key_low for part in _SENSITIVE_KEY_PARTS) and not key_low.endswith(
                ("_configured", "_mode", "_env", "_required", "_present")
            ):
                out[k] = "[REDACTED]" if v else ""
            else:
                out[k] = redact_dict(v, extra_secrets)
        return out
    if isinstance(value, list):
        return [redact_dict(item, extra_secrets) for item in value]
    if isinstance(value, str):
        return redact_secret(value, extra_secrets)
    return value


@dataclass(frozen=True)
class EndpointValidationResult:
    valid: bool
    normalized_url: str
    network_class: str  # "loopback", "private", "cgnat", "public", "hostname", "invalid"
    tls_enabled: bool
    warnings: tuple[str, ...] = ()
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "normalized_url": self.normalized_url,
            "network_class": self.network_class,
            "tls_enabled": self.tls_enabled,
            "warnings": list(self.warnings),
            "error": self.error,
        }


def validate_ollama_url(
    raw_url: str,
    *,
    is_remote: bool,
    auth_configured: bool = False,
    allow_insecure_http_remote: bool = False,
    allow_public_remote: bool = False,
) -> EndpointValidationResult:
    """Validate and classify an Ollama base URL safely."""
    candidate = (raw_url or "").strip().rstrip("/")
    if not candidate:
        return EndpointValidationResult(
            valid=False,
            normalized_url="",
            network_class="invalid",
            tls_enabled=False,
            error="Endpoint URL is empty.",
        )

    parsed = urlparse(candidate)
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"http", "https"}:
        return EndpointValidationResult(
            valid=False,
            normalized_url="",
            network_class="invalid",
            tls_enabled=False,
            error=f"Unsupported URL scheme {scheme!r}; only http and https are allowed.",
        )
    if parsed.username or parsed.password:
        return EndpointValidationResult(
            valid=False,
            normalized_url="",
            network_class="invalid",
            tls_enabled=scheme == "https",
            error="Do not embed credentials directly inside the URL; store auth tokens securely instead.",
        )
    if parsed.query or parsed.fragment:
        return EndpointValidationResult(
            valid=False,
            normalized_url="",
            network_class="invalid",
            tls_enabled=scheme == "https",
            error="Base endpoint URL must not contain query parameters or fragments.",
        )

    host = (parsed.hostname or "").strip()
    if not host:
        return EndpointValidationResult(
            valid=False,
            normalized_url="",
            network_class="invalid",
            tls_enabled=scheme == "https",
            error="Endpoint URL is missing a hostname or IP address.",
        )

    try:
        port = parsed.port
    except ValueError:
        return EndpointValidationResult(
            valid=False,
            normalized_url="",
            network_class="invalid",
            tls_enabled=scheme == "https",
            error="Endpoint URL contains an invalid port.",
        )

    warnings: list[str] = []
    network_class = "hostname"
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address | None = None
    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if ip_obj.version == 4 and ip_obj in _LINK_LOCAL_V4:
            return EndpointValidationResult(
                valid=False,
                normalized_url="",
                network_class="invalid",
                tls_enabled=scheme == "https",
                error=f"Link-local/metadata IP address {host} is blocked for safety.",
            )
        if ip_obj.is_unspecified or ip_obj.is_multicast:
            return EndpointValidationResult(
                valid=False,
                normalized_url="",
                network_class="invalid",
                tls_enabled=scheme == "https",
                error=f"Invalid Ollama target address {host}.",
            )
        if ip_obj.is_loopback:
            network_class = "loopback"
        elif ip_obj.version == 4 and ip_obj in _TAILSCALE_CGNAT_V4:
            network_class = "cgnat"
        elif ip_obj.is_private:
            network_class = "private"
        else:
            network_class = "public"
    else:
        low_host = host.lower()
        if low_host in {"localhost", "localhost.localdomain"}:
            network_class = "loopback"
        elif low_host.endswith((".local", ".lan", ".home", ".internal", ".ts.net")):
            network_class = "private"
        else:
            network_class = "hostname"

    if not is_remote and network_class != "loopback":
        return EndpointValidationResult(
            valid=False,
            normalized_url="",
            network_class=network_class,
            tls_enabled=scheme == "https",
            error=f"Local Ollama endpoint must target loopback (127.0.0.1 / localhost), got {host!r}.",
        )

    if is_remote:
        if network_class == "public" and not allow_public_remote:
            if scheme != "https" or not auth_configured:
                return EndpointValidationResult(
                    valid=False,
                    normalized_url="",
                    network_class="public",
                    tls_enabled=scheme == "https",
                    error=(
                        "Refusing unencrypted or unauthenticated public IP endpoint. "
                        "Use a private LAN/Tailscale/WireGuard address or HTTPS with auth configured."
                    ),
                )
        if scheme == "http" and network_class == "hostname" and not allow_insecure_http_remote:
            warnings.append(
                "Remote HTTP without TLS should only be used over a trusted private network or VPN tunnel."
            )
        if not auth_configured and network_class in {"public", "hostname"}:
            warnings.append(
                "No remote auth token is configured; ensure your reverse proxy/VPN restricts access."
            )

    base_path = parsed.path.rstrip("/")
    netloc = f"[{host}]" if ":" in host else host
    if port is not None:
        netloc = f"{netloc}:{port}"
    normalized = f"{scheme}://{netloc}{base_path}"
    return EndpointValidationResult(
        valid=True,
        normalized_url=normalized,
        network_class=network_class,
        tls_enabled=scheme == "https",
        warnings=tuple(warnings),
    )


class SecretStore:
    """Stores remote auth credentials with chmod 0600 outside logs and JSON config."""

    ENV_VAR_NAME = "ZERO_OLLAMA_REMOTE_TOKEN"

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.secrets_dir = self.root_dir / ".secrets"
        self.secret_file = self.secrets_dir / "ollama_remote.json"
        self._lock = threading.Lock()

    def get_remote_token(self) -> tuple[str | None, str]:
        """Return (token, source) prioritizing ZERO_OLLAMA_REMOTE_TOKEN env var."""
        env_token = os.environ.get(self.ENV_VAR_NAME, "").strip()
        if env_token:
            return env_token, "env_var"

        with self._lock:
            if not self.secret_file.is_file():
                return None, "none"
            try:
                raw = json.loads(self.secret_file.read_text(encoding="utf-8"))
                tok = str(raw.get("remote_token", "")).strip()
                if tok:
                    return tok, "secret_file"
            except (OSError, json.JSONDecodeError):
                return None, "none"
        return None, "none"

    def has_remote_token(self) -> bool:
        token, _ = self.get_remote_token()
        return bool(token)

    def set_remote_token(self, token: str) -> None:
        cleaned = token.strip()
        if not cleaned:
            self.clear_remote_token()
            return
        with self._lock:
            self.secrets_dir.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(self.secrets_dir, 0o700)
            except OSError:
                pass
            payload = {"remote_token": cleaned}
            self.secret_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            try:
                os.chmod(self.secret_file, 0o600)
            except OSError:
                pass

    def clear_remote_token(self) -> None:
        with self._lock:
            if self.secret_file.exists():
                self.secret_file.unlink()


class SlidingWindowRateLimiter:
    """Thread-safe sliding window rate limiter for outbound remote Ollama requests."""

    def __init__(self, max_requests_per_minute: int = 60) -> None:
        self.max_requests_per_minute = max(1, int(max_requests_per_minute))
        self._timestamps: deque[float] = deque()
        self._lock = threading.Lock()

    def check_and_record(self) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            while self._timestamps and self._timestamps[0] < cutoff:
                self._timestamps.popleft()
            if len(self._timestamps) >= self.max_requests_per_minute:
                oldest = self._timestamps[0]
                retry_after = max(1, int(60.0 - (now - oldest) + 0.99))
                return False, retry_after
            self._timestamps.append(now)
            return True, 0


@dataclass
class OllamaEndpointConfig:
    enabled: bool = True
    base_url: str = ""
    default_model: str = ""
    verify_tls: bool = True
    ca_bundle_path: str = ""
    timeout_seconds: int = 120
    max_retries: int = 2
    rate_limit_rpm: int = 60
    allow_insecure_http: bool = False
    allow_public_remote: bool = False
    experimental_android: bool = False

    def to_safe_dict(self, auth_configured: bool = False) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "base_url": self.base_url,
            "default_model": self.default_model,
            "verify_tls": self.verify_tls,
            "ca_bundle_path": self.ca_bundle_path,
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "rate_limit_rpm": self.rate_limit_rpm,
            "allow_insecure_http": self.allow_insecure_http,
            "allow_public_remote": self.allow_public_remote,
            "experimental_android": self.experimental_android,
            "auth_configured": auth_configured,
        }


@dataclass
class OllamaDeploymentConfig:
    deployment: str = "both"  # "local", "remote", "both"
    active_endpoint: str = "remote"  # "local", "remote"
    selection_mode: str = "preferred"  # "preferred", "manual", "local", "remote"
    fallback_enabled: bool = False
    fallback_endpoint: str | None = None
    embedding_model: str = ""
    local: OllamaEndpointConfig = field(
        default_factory=lambda: OllamaEndpointConfig(
            enabled=True,
            base_url="http://127.0.0.1:11434",
            verify_tls=False,
            timeout_seconds=120,
            max_retries=1,
            rate_limit_rpm=240,
            experimental_android=True,
        )
    )
    remote: OllamaEndpointConfig = field(
        default_factory=lambda: OllamaEndpointConfig(
            enabled=True,
            base_url="",
            verify_tls=True,
            timeout_seconds=120,
            max_retries=2,
            rate_limit_rpm=60,
            experimental_android=False,
        )
    )


@dataclass
class ProviderConfiguration:
    provider: str = "ollama"  # "ollama" or "llama.cpp"
    fallback_provider: str | None = None
    sequential_inference: bool = True
    ollama: OllamaDeploymentConfig = field(default_factory=OllamaDeploymentConfig)
    agent_providers: dict[str, str] = field(default_factory=dict)

    def to_safe_dict(self, secret_store: SecretStore | None = None) -> dict[str, Any]:
        auth_tok, auth_source = secret_store.get_remote_token() if secret_store else (None, "none")
        auth_ok = bool(auth_tok)
        return {
            "provider": self.provider,
            "fallback_provider": self.fallback_provider,
            "sequential_inference": self.sequential_inference,
            "agent_providers": dict(self.agent_providers),
            "ollama": {
                "deployment": self.ollama.deployment,
                "active_endpoint": self.ollama.active_endpoint,
                "selection_mode": self.ollama.selection_mode,
                "fallback_enabled": self.ollama.fallback_enabled,
                "fallback_endpoint": self.ollama.fallback_endpoint,
                "embedding_model": self.ollama.embedding_model,
                "local": self.ollama.local.to_safe_dict(auth_configured=False),
                "remote": {
                    **self.ollama.remote.to_safe_dict(auth_configured=auth_ok),
                    "auth_source": auth_source,
                },
            },
        }


def _endpoint_from_dict(raw: dict[str, Any], defaults: OllamaEndpointConfig) -> OllamaEndpointConfig:
    return OllamaEndpointConfig(
        enabled=bool(raw.get("enabled", defaults.enabled)),
        base_url=str(raw.get("base_url", defaults.base_url)).strip().rstrip("/"),
        default_model=str(raw.get("default_model", defaults.default_model)).strip(),
        verify_tls=bool(raw.get("verify_tls", defaults.verify_tls)),
        ca_bundle_path=str(raw.get("ca_bundle_path", defaults.ca_bundle_path)).strip(),
        timeout_seconds=max(5, int(raw.get("timeout_seconds", defaults.timeout_seconds))),
        max_retries=max(0, min(5, int(raw.get("max_retries", defaults.max_retries)))),
        rate_limit_rpm=max(1, int(raw.get("rate_limit_rpm", defaults.rate_limit_rpm))),
        allow_insecure_http=bool(raw.get("allow_insecure_http", defaults.allow_insecure_http)),
        allow_public_remote=bool(raw.get("allow_public_remote", defaults.allow_public_remote)),
        experimental_android=bool(raw.get("experimental_android", defaults.experimental_android)),
    )


def provider_config_path(root_dir: Path) -> Path:
    return Path(root_dir).resolve() / "config" / "providers.json"


def load_provider_configuration(root_dir: Path) -> ProviderConfiguration:
    """Load provider configuration from config/providers.json + safe env overrides."""
    cfg = ProviderConfiguration()
    path = provider_config_path(root_dir)
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                prov = str(raw.get("provider", cfg.provider)).strip().lower()
                if prov in VALID_PROVIDERS:
                    cfg.provider = prov
                fb_prov = raw.get("fallback_provider")
                cfg.fallback_provider = str(fb_prov).strip().lower() if fb_prov else None
                cfg.sequential_inference = bool(raw.get("sequential_inference", True))
                if isinstance(raw.get("agent_providers"), dict):
                    cfg.agent_providers = {
                        str(k).upper(): str(v).lower() for k, v in raw["agent_providers"].items()
                    }

                ol = raw.get("ollama", {})
                if isinstance(ol, dict):
                    dep = str(ol.get("deployment", cfg.ollama.deployment)).strip().lower()
                    if dep in VALID_OLLAMA_DEPLOYMENTS:
                        cfg.ollama.deployment = dep
                    active_ep = str(ol.get("active_endpoint", cfg.ollama.active_endpoint)).strip().lower()
                    if active_ep in VALID_ENDPOINT_MODES:
                        cfg.ollama.active_endpoint = active_ep
                    sel = str(ol.get("selection_mode", cfg.ollama.selection_mode)).strip().lower()
                    if sel in VALID_SELECTION_MODES:
                        cfg.ollama.selection_mode = sel
                    cfg.ollama.fallback_enabled = bool(ol.get("fallback_enabled", False))
                    fb_ep = ol.get("fallback_endpoint")
                    cfg.ollama.fallback_endpoint = (
                        str(fb_ep).strip().lower() if fb_ep in VALID_ENDPOINT_MODES else None
                    )
                    cfg.ollama.embedding_model = str(ol.get("embedding_model", "")).strip()
                    if isinstance(ol.get("local"), dict):
                        cfg.ollama.local = _endpoint_from_dict(ol["local"], cfg.ollama.local)
                    if isinstance(ol.get("remote"), dict):
                        cfg.ollama.remote = _endpoint_from_dict(ol["remote"], cfg.ollama.remote)
        except (OSError, json.JSONDecodeError, ValueError):
            pass

    # Explicit environment overrides (never store secrets in providers.json)
    env_provider = os.environ.get("ZERO_AI_PROVIDER", "").strip().lower()
    if env_provider in VALID_PROVIDERS:
        cfg.provider = env_provider
    elif not path.is_file() and (
        os.environ.get("ZERO_LLAMA_BIN", "").strip()
        or os.environ.get("ZERO_LLM_BACKEND", "").strip().lower() == "llama.cpp"
    ):
        cfg.provider = "llama.cpp"

    env_active = os.environ.get("ZERO_OLLAMA_MODE", "").strip().lower()
    if env_active in VALID_ENDPOINT_MODES:
        cfg.ollama.active_endpoint = env_active

    env_local_url = os.environ.get("ZERO_OLLAMA_LOCAL_URL", "").strip().rstrip("/")
    if env_local_url:
        cfg.ollama.local.base_url = env_local_url

    env_remote_url = os.environ.get("ZERO_OLLAMA_REMOTE_URL", "").strip().rstrip("/")
    if env_remote_url:
        cfg.ollama.remote.base_url = env_remote_url

    env_model = os.environ.get("ZERO_OLLAMA_MODEL", "").strip()
    if env_model:
        cfg.ollama.remote.default_model = cfg.ollama.remote.default_model or env_model
        cfg.ollama.local.default_model = cfg.ollama.local.default_model or env_model

    return cfg


def save_provider_configuration(root_dir: Path, cfg: ProviderConfiguration) -> Path:
    """Persist non-secret provider configuration to config/providers.json."""
    path = provider_config_path(root_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "provider": cfg.provider,
        "fallback_provider": cfg.fallback_provider,
        "sequential_inference": cfg.sequential_inference,
        "agent_providers": cfg.agent_providers,
        "ollama": {
            "deployment": cfg.ollama.deployment,
            "active_endpoint": cfg.ollama.active_endpoint,
            "selection_mode": cfg.ollama.selection_mode,
            "fallback_enabled": cfg.ollama.fallback_enabled,
            "fallback_endpoint": cfg.ollama.fallback_endpoint,
            "embedding_model": cfg.ollama.embedding_model,
            "local": asdict(cfg.ollama.local),
            "remote": asdict(cfg.ollama.remote),
        },
    }
    # Defensive guarantee: redact any accidental secret fields before persisting JSON config
    safe_payload = redact_dict(payload)
    path.write_text(json.dumps(safe_payload, indent=2) + "\n", encoding="utf-8")
    return path
