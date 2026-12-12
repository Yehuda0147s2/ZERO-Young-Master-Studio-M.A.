"""Pure-stdlib HTTP/HTTPS client for the official Ollama REST API."""

from __future__ import annotations

from dataclasses import dataclass
import http.client
import json
import socket
import ssl
import threading
import time
from typing import Any, Callable, Iterator
from urllib.parse import urlparse

from integrations.providers.config import (
    OllamaEndpointConfig,
    SlidingWindowRateLimiter,
    redact_secret,
    validate_ollama_url,
)


@dataclass
class OllamaClientError(RuntimeError):
    category: str
    message: str
    status_code: int | None = None
    retryable: bool = False

    def __str__(self) -> str:
        return self.message


class OllamaClient:
    """Zero-dependency HTTP/HTTPS client implementing Ollama's official API surface."""

    def __init__(
        self,
        endpoint: OllamaEndpointConfig,
        *,
        is_remote: bool,
        token_provider: Callable[[], str | None] | None = None,
        rate_limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        self.endpoint = endpoint
        self.is_remote = is_remote
        self._token_provider = token_provider
        self._rate_limiter = rate_limiter or SlidingWindowRateLimiter(endpoint.rate_limit_rpm)
        self._active_lock = threading.Lock()
        self._active_conns: set[http.client.HTTPConnection] = set()

    def _current_token(self) -> str | None:
        if self._token_provider is None:
            return None
        tok = self._token_provider()
        return tok.strip() if tok else None

    def _secrets_to_redact(self) -> list[str]:
        tok = self._current_token()
        return [tok] if tok else []

    def _sanitize_error(self, text: str) -> str:
        return redact_secret(text, self._secrets_to_redact())

    def validate_target(self) -> tuple[bool, str, str | None, list[str]]:
        tok = self._current_token()
        res = validate_ollama_url(
            self.endpoint.base_url,
            is_remote=self.is_remote,
            auth_configured=bool(tok),
            allow_insecure_http_remote=self.endpoint.allow_insecure_http,
            allow_public_remote=self.endpoint.allow_public_remote,
        )
        return res.valid, res.normalized_url, res.error, list(res.warnings)

    def _build_ssl_context(self) -> ssl.SSLContext:
        if not self.endpoint.verify_tls:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return ctx
        if self.endpoint.ca_bundle_path:
            return ssl.create_default_context(cafile=self.endpoint.ca_bundle_path)
        return ssl.create_default_context()

    def _open_connection(
        self,
        base_url: str,
        timeout_seconds: int,
    ) -> tuple[http.client.HTTPConnection, str]:
        parsed = urlparse(base_url)
        host = parsed.hostname or ""
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        base_path = parsed.path.rstrip("/")
        if parsed.scheme == "https":
            conn: http.client.HTTPConnection = http.client.HTTPSConnection(
                host,
                port=port,
                timeout=max(1, int(timeout_seconds)),
                context=self._build_ssl_context(),
            )
        else:
            conn = http.client.HTTPConnection(
                host,
                port=port,
                timeout=max(1, int(timeout_seconds)),
            )
        return conn, base_path

    def cancel_active_requests(self) -> int:
        with self._active_lock:
            conns = list(self._active_conns)
        cancelled = 0
        for conn in conns:
            try:
                conn.close()
                cancelled += 1
            except Exception:
                pass
        return cancelled

    def _prepare_headers(self, has_body: bool) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "User-Agent": "ZERO-YoungMasterStudio/0.3.0",
        }
        if has_body:
            headers["Content-Type"] = "application/json"
        tok = self._current_token()
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
        return headers

    def request_json(
        self,
        method: str,
        api_path: str,
        payload: dict[str, Any] | None = None,
        *,
        timeout_seconds: int | None = None,
        retries: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        ok, base_url, err_msg, _ = self.validate_target()
        if not ok:
            raise OllamaClientError(
                category="invalid_endpoint",
                message=err_msg or "Ollama endpoint is not configured.",
            )

        if self._rate_limiter is not None:
            allowed, retry_after = self._rate_limiter.check_and_record()
            if not allowed:
                raise OllamaClientError(
                    category="rate_limited",
                    message=f"Outbound Ollama rate limit exceeded; retry after {retry_after}s.",
                    retryable=False,
                )

        eff_timeout = max(1, int(timeout_seconds or self.endpoint.timeout_seconds))
        eff_retries = max(0, int(self.endpoint.max_retries if retries is None else retries))
        body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None

        last_exc: OllamaClientError | None = None
        for attempt in range(eff_retries + 1):
            if cancel_event is not None and cancel_event.is_set():
                raise OllamaClientError(category="cancelled", message="Request cancelled.")

            conn: http.client.HTTPConnection | None = None
            try:
                conn, base_path = self._open_connection(base_url, eff_timeout)
                with self._active_lock:
                    self._active_conns.add(conn)
                full_path = f"{base_path}{api_path}"
                conn.request(method.upper(), full_path, body=body_bytes, headers=self._prepare_headers(payload is not None))
                resp = conn.getresponse()
                raw = resp.read()
                if cancel_event is not None and cancel_event.is_set():
                    raise OllamaClientError(category="cancelled", message="Request cancelled.")
                text = raw.decode("utf-8", errors="replace")

                if resp.status in (401, 403):
                    raise OllamaClientError(
                        category="auth_failed",
                        status_code=resp.status,
                        message=f"Authentication failed ({resp.status}) at Ollama endpoint.",
                    )
                if resp.status == 404:
                    detail = self._extract_error_detail(text) or f"Resource not found at {api_path}"
                    cat = "invalid_model" if "model" in detail.lower() else "http_error"
                    raise OllamaClientError(
                        category=cat,
                        status_code=404,
                        message=self._sanitize_error(detail),
                    )
                if resp.status == 429:
                    raise OllamaClientError(
                        category="rate_limited",
                        status_code=429,
                        message="Ollama endpoint returned HTTP 429 Too Many Requests.",
                        retryable=attempt < eff_retries,
                    )
                if resp.status >= 500:
                    detail = self._extract_error_detail(text) or f"Ollama server error HTTP {resp.status}"
                    raise OllamaClientError(
                        category="server_error",
                        status_code=resp.status,
                        message=self._sanitize_error(detail),
                        retryable=attempt < eff_retries,
                    )
                if resp.status >= 400:
                    detail = self._extract_error_detail(text) or f"HTTP {resp.status}"
                    cat = "invalid_model" if "model" in detail.lower() else "http_error"
                    raise OllamaClientError(
                        category=cat,
                        status_code=resp.status,
                        message=self._sanitize_error(detail),
                    )

                if not text.strip():
                    return {}
                try:
                    parsed = json.loads(text)
                    return parsed if isinstance(parsed, dict) else {"data": parsed}
                except json.JSONDecodeError as exc:
                    raise OllamaClientError(
                        category="invalid_response",
                        status_code=resp.status,
                        message=f"Malformed JSON from Ollama: {exc}",
                    ) from exc

            except ssl.SSLError as exc:
                raise OllamaClientError(
                    category="tls_error",
                    message=self._sanitize_error(f"TLS verification failed: {exc}"),
                    retryable=False,
                ) from exc
            except (TimeoutError, socket.timeout) as exc:
                last_exc = OllamaClientError(
                    category="timeout",
                    message=f"Ollama request timed out after {eff_timeout}s: {exc}",
                    retryable=attempt < eff_retries,
                )
            except (ConnectionError, OSError, http.client.HTTPException) as exc:
                if cancel_event is not None and cancel_event.is_set():
                    raise OllamaClientError(category="cancelled", message="Request cancelled.") from exc
                last_exc = OllamaClientError(
                    category="unreachable",
                    message=self._sanitize_error(f"Could not reach Ollama at {base_url}: {exc}"),
                    retryable=attempt < eff_retries,
                )
            except OllamaClientError as exc:
                last_exc = exc
                if not exc.retryable:
                    raise
            finally:
                if conn is not None:
                    with self._active_lock:
                        self._active_conns.discard(conn)
                    try:
                        conn.close()
                    except Exception:
                        pass

            if last_exc is not None and last_exc.retryable and attempt < eff_retries:
                time.sleep(min(2.0, 0.2 * (2**attempt)))
                continue
            if last_exc is not None:
                raise last_exc

        raise OllamaClientError(category="unreachable", message="Ollama request failed.")

    def stream_ndjson(
        self,
        api_path: str,
        payload: dict[str, Any],
        *,
        timeout_seconds: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Stream newline-delimited JSON events with cancellation support."""
        ok, base_url, err_msg, _ = self.validate_target()
        if not ok:
            raise OllamaClientError(
                category="invalid_endpoint",
                message=err_msg or "Ollama endpoint is not configured.",
            )

        if self._rate_limiter is not None:
            allowed, retry_after = self._rate_limiter.check_and_record()
            if not allowed:
                raise OllamaClientError(
                    category="rate_limited",
                    message=f"Outbound Ollama rate limit exceeded; retry after {retry_after}s.",
                )

        eff_timeout = max(1, int(timeout_seconds or self.endpoint.timeout_seconds))
        body_bytes = json.dumps(payload).encode("utf-8")
        conn: http.client.HTTPConnection | None = None
        try:
            conn, base_path = self._open_connection(base_url, eff_timeout)
            with self._active_lock:
                self._active_conns.add(conn)
            conn.request("POST", f"{base_path}{api_path}", body=body_bytes, headers=self._prepare_headers(True))
            resp = conn.getresponse()

            if resp.status in (401, 403):
                raise OllamaClientError(
                    category="auth_failed",
                    status_code=resp.status,
                    message=f"Authentication failed ({resp.status}) at Ollama endpoint.",
                )
            if resp.status >= 400:
                raw = resp.read().decode("utf-8", errors="replace")
                detail = self._extract_error_detail(raw) or f"HTTP {resp.status}"
                cat = "invalid_model" if "model" in detail.lower() else "http_error"
                raise OllamaClientError(
                    category=cat,
                    status_code=resp.status,
                    message=self._sanitize_error(detail),
                )

            while True:
                if cancel_event is not None and cancel_event.is_set():
                    raise OllamaClientError(category="cancelled", message="Streaming request cancelled.")
                line_bytes = resp.readline()
                if not line_bytes:
                    break
                line = line_bytes.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                event = json.loads(line)
                if isinstance(event, dict):
                    if event.get("error"):
                        msg = self._sanitize_error(str(event["error"]))
                        cat = "invalid_model" if "model" in msg.lower() else "server_error"
                        raise OllamaClientError(category=cat, message=msg)
                    yield event
        except ssl.SSLError as exc:
            raise OllamaClientError(
                category="tls_error",
                message=self._sanitize_error(f"TLS verification failed: {exc}"),
            ) from exc
        except (TimeoutError, socket.timeout) as exc:
            raise OllamaClientError(
                category="timeout",
                message=f"Ollama streaming timed out after {eff_timeout}s: {exc}",
            ) from exc
        except (ConnectionError, OSError, http.client.HTTPException) as exc:
            if cancel_event is not None and cancel_event.is_set():
                raise OllamaClientError(category="cancelled", message="Streaming request cancelled.") from exc
            raise OllamaClientError(
                category="unreachable",
                message=self._sanitize_error(f"Streaming connection failed for {base_url}: {exc}"),
            ) from exc
        finally:
            if conn is not None:
                with self._active_lock:
                    self._active_conns.discard(conn)
                try:
                    conn.close()
                except Exception:
                    pass

    @staticmethod
    def _extract_error_detail(raw_text: str) -> str:
        try:
            parsed = json.loads(raw_text)
            if isinstance(parsed, dict) and parsed.get("error"):
                return str(parsed["error"])
        except json.JSONDecodeError:
            pass
        return raw_text.strip()[:300]

    # Official Ollama REST endpoints

    def version(self, timeout_seconds: int = 5) -> dict[str, Any]:
        return self.request_json("GET", "/api/version", timeout_seconds=timeout_seconds, retries=0)

    def tags(self, timeout_seconds: int = 10) -> dict[str, Any]:
        return self.request_json("GET", "/api/tags", timeout_seconds=timeout_seconds, retries=1)

    def ps(self, timeout_seconds: int = 10) -> dict[str, Any]:
        return self.request_json("GET", "/api/ps", timeout_seconds=timeout_seconds, retries=0)

    def show(self, model_name: str, timeout_seconds: int = 15) -> dict[str, Any]:
        return self.request_json(
            "POST",
            "/api/show",
            {"model": model_name},
            timeout_seconds=timeout_seconds,
            retries=0,
        )

    def generate(
        self,
        model_name: str,
        prompt: str,
        *,
        system: str = "",
        options: dict[str, Any] | None = None,
        format_schema: str | dict[str, Any] | None = None,
        keep_alive: int | str | None = None,
        timeout_seconds: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": model_name,
            "prompt": prompt,
            "stream": False,
        }
        if system.strip():
            body["system"] = system.strip()
        if options:
            body["options"] = options
        if format_schema is not None:
            body["format"] = format_schema
        if keep_alive is not None:
            body["keep_alive"] = keep_alive
        return self.request_json(
            "POST",
            "/api/generate",
            body,
            timeout_seconds=timeout_seconds,
            cancel_event=cancel_event,
        )

    def chat(
        self,
        model_name: str,
        messages: list[dict[str, Any]],
        *,
        options: dict[str, Any] | None = None,
        tools: list[dict[str, Any]] | None = None,
        format_schema: str | dict[str, Any] | None = None,
        keep_alive: int | str | None = None,
        timeout_seconds: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "stream": False,
        }
        if options:
            body["options"] = options
        if tools:
            body["tools"] = tools
        if format_schema is not None:
            body["format"] = format_schema
        if keep_alive is not None:
            body["keep_alive"] = keep_alive
        return self.request_json(
            "POST",
            "/api/chat",
            body,
            timeout_seconds=timeout_seconds,
            cancel_event=cancel_event,
        )

    def stream_chat(
        self,
        model_name: str,
        messages: list[dict[str, Any]],
        *,
        options: dict[str, Any] | None = None,
        format_schema: str | dict[str, Any] | None = None,
        keep_alive: int | str | None = None,
        timeout_seconds: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[dict[str, Any]]:
        body: dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "stream": True,
        }
        if options:
            body["options"] = options
        if format_schema is not None:
            body["format"] = format_schema
        if keep_alive is not None:
            body["keep_alive"] = keep_alive
        return self.stream_ndjson(
            "/api/chat",
            body,
            timeout_seconds=timeout_seconds,
            cancel_event=cancel_event,
        )

    def embed(
        self,
        model_name: str,
        texts: list[str],
        *,
        timeout_seconds: int = 60,
    ) -> dict[str, Any]:
        """Call /api/embed, falling back cleanly to legacy /api/embeddings for older Ollama hosts."""
        try:
            res = self.request_json(
                "POST",
                "/api/embed",
                {"model": model_name, "input": texts if len(texts) > 1 else (texts[0] if texts else "")},
                timeout_seconds=timeout_seconds,
                retries=1,
            )
            vectors = res.get("embeddings")
            if isinstance(vectors, list):
                return {"model": res.get("model", model_name), "embeddings": vectors}
        except OllamaClientError as exc:
            if exc.status_code != 404:
                raise

        # Legacy Ollama fallback: /api/embeddings accepts single string "prompt"
        vectors: list[list[float]] = []
        for item in texts:
            legacy = self.request_json(
                "POST",
                "/api/embeddings",
                {"model": model_name, "prompt": item},
                timeout_seconds=timeout_seconds,
                retries=1,
            )
            vec = legacy.get("embedding")
            if not isinstance(vec, list):
                raise OllamaClientError(
                    category="invalid_response",
                    message="Ollama embeddings endpoint did not return a vector.",
                )
            vectors.append(vec)
        return {"model": model_name, "embeddings": vectors}

    def pull(
        self,
        model_name: str,
        *,
        approved: bool = False,
        timeout_seconds: int = 600,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Pull a model only when explicit user approval is granted."""
        if not approved:
            raise OllamaClientError(
                category="approval_required",
                message="Model pull cancelled: explicit user approval is required.",
            )
        return self.stream_ndjson(
            "/api/pull",
            {"model": model_name, "stream": True},
            timeout_seconds=timeout_seconds,
            cancel_event=cancel_event,
        )

    def unload(self, model_name: str, timeout_seconds: int = 10) -> dict[str, Any]:
        return self.request_json(
            "POST",
            "/api/generate",
            {"model": model_name, "prompt": "", "keep_alive": 0, "stream": False},
            timeout_seconds=timeout_seconds,
            retries=0,
        )
