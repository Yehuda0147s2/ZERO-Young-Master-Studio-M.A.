"""`zero ollama ...` commands for Dual Ollama (Local Experimental + Remote Primary)."""

from __future__ import annotations

import getpass
import json
import os
import sys
from typing import Any

from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from integrations.llm.types import InferenceRequest
from integrations.ollama.providers import OllamaProvider
from integrations.providers.config import redact_dict, redact_secret


def _get_ollama_provider(orchestrator: ZeroOrchestrator, mode: str | None) -> OllamaProvider:
    prov = orchestrator.providers.get_ollama_provider(mode)
    if not isinstance(prov, OllamaProvider):
        raise RuntimeError("Resolved provider is not an OllamaProvider.")
    return prov


def run_ollama_status(mode: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    status = orchestrator.providers.get_provider_status(probe_network=True)

    if mode in {"local", "remote"}:
        key = "ollama_local" if mode == "local" else "ollama_remote"
        ep_status = status["providers"][key]
        ep_cfg = status["configuration"]["ollama"][mode]
        payload = {
            "mode": mode,
            "active_provider": status["active_provider"],
            "active_endpoint": status["active_endpoint"],
            "status": ep_status,
            "config": ep_cfg,
            "capabilities": status["capabilities"],
        }
        if as_json:
            print(json.dumps(redact_dict(payload), indent=2))
        else:
            label = "Local Ollama (Experimental)" if mode == "local" else "Remote Ollama (Primary Recommended)"
            print(f"ZERO {label} Status:")
            print(f"  Configured  : {ep_status['configured']}")
            print(f"  Available   : {ep_status['available']}")
            print(f"  Endpoint    : {ep_status['base_url'] or '(not configured)'}")
            if ep_status.get("version"):
                print(f"  Version     : {ep_status['version']} ({ep_status['latency_ms']}ms)")
            if ep_status.get("error"):
                print(f"  Note        : {ep_status['error']}")
            if mode == "local":
                print(f"  Binary      : {status['capabilities'].get('local_ollama_binary') or 'not found'}")
                print(f"  Android Note: {status['capabilities']['android_official_support_note']}")
            else:
                print(f"  Verify TLS  : {ep_cfg['verify_tls']} | Auth Configured: {ep_cfg['auth_configured']}")
        return 0

    if as_json:
        print(json.dumps(redact_dict(status), indent=2))
    else:
        rem = status["providers"]["ollama_remote"]
        loc = status["providers"]["ollama_local"]
        print("ZERO Dual Ollama Deployment Status:")
        print(
            f"  Active Provider : {status['active_provider']} "
            f"(endpoint={status['active_endpoint']}, mode={status['selection_mode']}, fallback={status['fallback_enabled']})"
        )
        print(
            f"  Remote (Primary): available={rem['available']} configured={rem['configured']} "
            f"url={rem['base_url'] or '(not set)'} ver={rem.get('version') or '-'}"
        )
        print(
            f"  Local (Exptl)   : available={loc['available']} configured={loc['configured']} "
            f"url={loc['base_url'] or '(not set)'} ver={loc.get('version') or '-'}"
        )
        if rem.get("error"):
            print(f"  Remote Note     : {rem['error']}")
        if loc.get("error"):
            print(f"  Local Note      : {loc['error']}")
    return 0


def run_ollama_remote_configure(
    *,
    base_url: str | None = None,
    default_model: str | None = None,
    embedding_model: str | None = None,
    verify_tls: bool | None = None,
    timeout_seconds: int | None = None,
    prompt_token: bool = False,
    token_env: str | None = None,
    clear_token: bool = False,
    allow_insecure_http: bool | None = None,
    allow_public_remote: bool | None = None,
    selection_mode: str | None = None,
    fallback_enabled: bool | None = None,
    fallback_endpoint: str | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()

    resolved_url = base_url
    token_value: str | None = None

    if token_env:
        env_val = os.environ.get(token_env, "").strip()
        if not env_val:
            msg = f"Environment variable {token_env} is empty or unset."
            print(json.dumps({"error": msg}) if as_json else f"[ERROR] {msg}", file=sys.stderr if not as_json else sys.stdout)
            return 2
        token_value = env_val
    elif prompt_token:
        if not sys.stdin.isatty():
            msg = "--prompt-token requires an interactive terminal; use --token-env ZERO_OLLAMA_REMOTE_TOKEN non-interactively."
            print(json.dumps({"error": msg}) if as_json else f"[ERROR] {msg}", file=sys.stderr if not as_json else sys.stdout)
            return 2
        entered = getpass.getpass("Remote Ollama Bearer token (leave blank to keep unchanged): ")
        if entered.strip():
            token_value = entered.strip()

    if resolved_url is None and sys.stdin.isatty() and not clear_token and default_model is None and token_value is None:
        entered_url = input("Remote Ollama base URL (e.g. http://192.168.1.50:11434 or https://ollama.tailnet.ts.net): ").strip()
        if entered_url:
            resolved_url = entered_url
        if not prompt_token and not clear_token:
            entered_tok = getpass.getpass("Bearer token (optional, hidden): ")
            if entered_tok.strip():
                token_value = entered_tok.strip()

    try:
        res = orchestrator.providers.configure_ollama_endpoint(
            mode="remote",
            base_url=resolved_url,
            token=token_value,
            clear_token=clear_token,
            default_model=default_model,
            embedding_model=embedding_model,
            verify_tls=verify_tls,
            timeout_seconds=timeout_seconds,
            selection_mode=selection_mode,
            fallback_enabled=fallback_enabled,
            fallback_endpoint=fallback_endpoint,
            allow_insecure_http=allow_insecure_http,
            allow_public_remote=allow_public_remote,
        )
    except ValueError as exc:
        err = redact_secret(str(exc), [token_value] if token_value else None)
        if as_json:
            print(json.dumps({"ok": False, "error": err}, indent=2))
        else:
            print(f"[ERROR] {err}", file=sys.stderr)
        return 2

    safe_res = redact_dict(res, [token_value] if token_value else None)
    if as_json:
        print(json.dumps(safe_res, indent=2))
    else:
        rem = safe_res["config"]["ollama"]["remote"]
        print("Configured Remote Ollama endpoint:")
        print(f"  Base URL       : {rem['base_url'] or '(unset)'}")
        print(f"  Default Model  : {rem['default_model'] or '(auto)'}")
        print(f"  Verify TLS     : {rem['verify_tls']}")
        print(f"  Auth Configured: {rem['auth_configured']} (source={rem['auth_source']})")
        for w in safe_res.get("warnings", []):
            print(f"  Warning        : {w}")
    return 0


def run_ollama_models(mode: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    provider = _get_ollama_provider(orchestrator, mode)
    res = provider.list_models()
    if as_json:
        print(json.dumps(redact_dict(res), indent=2))
    else:
        if not res["ok"]:
            print(f"[{str(res.get('failure_category') or 'ERROR').upper()}] {res.get('error')}")
            return 2
        models = res.get("models", [])
        if not models:
            print(f"No models reported by {provider.endpoint_mode} Ollama ({provider.endpoint.base_url}).")
        else:
            print(f"Ollama Models ({provider.endpoint_mode} @ {provider.endpoint.base_url}):")
            for m in models:
                name = m.get("name") or m.get("model") or "unknown"
                size_mb = round(int(m.get("size", 0)) / (1024 * 1024), 1) if m.get("size") else 0
                details = m.get("details", {}) if isinstance(m.get("details"), dict) else {}
                quant = details.get("quantization_level") or ""
                param = details.get("parameter_size") or ""
                print(f"  {name:<28} | {param:<8} | {quant:<8} | {size_mb} MB")
    return 0 if res.get("ok") else 2


def run_ollama_running(mode: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    provider = _get_ollama_provider(orchestrator, mode)
    res = provider.list_running_models()
    if as_json:
        print(json.dumps(redact_dict(res), indent=2))
    else:
        if not res["ok"]:
            print(f"[{str(res.get('failure_category') or 'ERROR').upper()}] {res.get('error')}")
            return 2
        models = res.get("models", [])
        if not models:
            print(f"No models currently running on {provider.endpoint_mode} Ollama.")
        else:
            print(f"Running Ollama Models ({provider.endpoint_mode}):")
            for m in models:
                name = m.get("name") or m.get("model") or "unknown"
                vram_mb = round(int(m.get("size_vram", 0)) / (1024 * 1024), 1) if m.get("size_vram") else 0
                print(f"  {name:<28} | vram={vram_mb} MB | expires={m.get('expires_at', '-')}")
    return 0 if res.get("ok") else 2


def run_ollama_inspect(model_name: str, mode: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    provider = _get_ollama_provider(orchestrator, mode)
    res = provider.inspect_model(model_name)
    if as_json:
        print(json.dumps(redact_dict(res), indent=2))
    else:
        if not res["ok"]:
            print(f"[{str(res.get('failure_category') or 'ERROR').upper()}] {res.get('error')}")
            return 2
        details = res.get("details", {})
        meta = details.get("details", {}) if isinstance(details.get("details"), dict) else {}
        print(f"Ollama Model Inspection: {model_name} ({provider.endpoint_mode})")
        print(f"  Family        : {meta.get('family') or '-'}")
        print(f"  Parameters    : {meta.get('parameter_size') or '-'}")
        print(f"  Quantization  : {meta.get('quantization_level') or '-'}")
        print(f"  Capabilities  : {', '.join(details.get('capabilities', [])) or '-'}")
    return 0 if res.get("ok") else 2


def run_ollama_pull(
    model_name: str,
    *,
    mode: str | None = None,
    yes: bool = False,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    provider = _get_ollama_provider(orchestrator, mode)

    approved = bool(yes)
    if not approved:
        if sys.stdin.isatty():
            ans = input(f"Approve downloading/pulling Ollama model {model_name!r} onto {provider.endpoint_mode} endpoint? [y/N]: ").strip().lower()
            approved = ans in {"y", "yes"}
        else:
            approved = False

    res = provider.pull_model(model_name, approved=approved)
    if as_json:
        print(json.dumps(redact_dict(res), indent=2))
    else:
        if res.get("ok"):
            print(f"[OK] Pulled {model_name} ({provider.endpoint_mode}): {res.get('status')}")
        elif res.get("cancelled"):
            print(f"[CANCELLED] {res.get('error')}")
        else:
            print(f"[{str(res.get('failure_category') or 'ERROR').upper()}] {res.get('error')}")
    return 0 if res.get("ok") else 2


def run_ollama_test(model_name: str, mode: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    provider = _get_ollama_provider(orchestrator, mode)
    resp = provider.chat(
        model_name,
        [
            {"role": "system", "content": "You are a concise verification assistant."},
            {"role": "user", "content": 'Reply with exact JSON: {"status": "ok"}'},
        ],
        max_tokens=48,
        temperature=0.0,
        context_length=512,
        timeout_seconds=30,
        format_schema="json",
    )
    if as_json:
        print(json.dumps(redact_dict(resp.to_dict()), indent=2))
    else:
        if resp.ok:
            print(f"[OK] {model_name} ({provider.endpoint_mode}) responded in {resp.duration_ms}ms:")
            print(f"  {resp.text}")
        else:
            tag = (resp.failure_category or resp.validation_status or "error").upper()
            print(f"[{tag}] {resp.error}")
    return 0 if resp.ok else 2


def run_ollama_chat(
    model_name: str,
    prompt: str,
    *,
    system_prompt: str = "",
    mode: str | None = None,
    stream: bool = False,
    json_format: bool = False,
    max_tokens: int = 256,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    provider = _get_ollama_provider(orchestrator, mode)

    messages: list[dict[str, Any]] = []
    if system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt.strip()})
    messages.append({"role": "user", "content": prompt})
    fmt = "json" if json_format else None

    if stream and not as_json:
        final_ok = False
        for chunk in provider.stream_chat(
            model_name,
            messages,
            max_tokens=max_tokens,
            format_schema=fmt,
        ):
            if chunk.get("done"):
                final_ok = bool(chunk.get("ok"))
                if not final_ok:
                    print(f"\n[{str(chunk.get('failure_category') or 'ERROR').upper()}] {chunk.get('error')}")
                else:
                    print()
                break
            sys.stdout.write(str(chunk.get("delta", "")))
            sys.stdout.flush()
        return 0 if final_ok else 2

    resp = provider.chat(
        model_name,
        messages,
        max_tokens=max_tokens,
        format_schema=fmt,
    )
    if as_json:
        print(json.dumps(redact_dict(resp.to_dict()), indent=2))
    else:
        if resp.ok:
            print(resp.text)
        else:
            tag = (resp.failure_category or resp.validation_status or "error").upper()
            print(f"[{tag}] {resp.error}")
    return 0 if resp.ok else 2


def run_ollama_embeddings(
    model_name: str,
    text: str,
    *,
    mode: str | None = None,
    store_key: str | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    provider = _get_ollama_provider(orchestrator, mode)
    res = provider.embeddings(model_name, [text])

    stored_record: dict[str, Any] | None = None
    if res.get("ok") and res.get("embeddings"):
        vec = res["embeddings"][0]
        if store_key:
            stored_record = orchestrator.memory.store_embedding(
                scope="cli_note",
                owner_id="ZERO",
                memory_key=store_key,
                source_text=text,
                model_name=str(res.get("model") or model_name),
                provider_name=f"ollama:{provider.endpoint_mode}",
                vector=vec,
            )

    payload = {
        **res,
        "dimensions": len(res["embeddings"][0]) if res.get("embeddings") else 0,
        "stored": stored_record,
    }
    if as_json:
        print(json.dumps(redact_dict(payload), indent=2))
    else:
        if res.get("ok"):
            dims = payload["dimensions"]
            print(f"[OK] Generated embedding via {model_name} ({provider.endpoint_mode}): dimensions={dims}")
            if stored_record:
                print(f"  Stored in SQLite: {stored_record['embedding_id']} (key={store_key})")
        else:
            print(f"[{str(res.get('failure_category') or 'ERROR').upper()}] {res.get('error')}")
    return 0 if res.get("ok") else 2
