"""`zero ai ...` commands for local llama.cpp runtime, GGUF validation, and direct inference."""

from __future__ import annotations

import json
from pathlib import Path

from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from integrations.llm.gguf_inspector import GgufFormatError


def run_ai_status(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    status = orchestrator.models.get_ai_status()
    if as_json:
        print(json.dumps(status, indent=2))
    else:
        rt = status["runtime"]
        res = status["resources"]
        termux = status["android_termux"]
        accel = ", ".join(rt["hardware_acceleration"]["available_backends"])
        print("ZERO Local AI Engine Status:")
        print(f"  Backend       : {rt['backend']} ({rt['mode']})")
        print(f"  Available     : {'YES' if rt['available'] else 'NO (install llama.cpp or set ZERO_LLAMA_BIN)'}")
        if rt.get("runtime_version"):
            print(f"  Version       : {rt['runtime_version']}")
        elif rt.get("compatibility_error"):
            print(f"  Runtime Note  : {rt['compatibility_error']}")
        print(f"  Acceleration  : {accel} (default={rt['hardware_acceleration']['default_backend']})")
        print(
            f"  Defaults      : single_model={rt['single_model_mode']} | ctx={rt['default_context_size']} "
            f"| threads={rt['default_threads']} | timeout={rt['default_timeout_seconds']}s"
        )
        print(f"  Models        : registered={status['models_registered']} loaded={status['models_loaded']}")
        print(
            f"  RAM / Threads : avail={res['ram_available_mb']}MB / budget={res['max_ram_budget_mb']}MB "
            f"| threads={res['recommended_threads']}"
        )
        print(
            f"  Host / Target : arch={termux['host_architecture']} | termux={termux['running_on_termux']} "
            f"| target={termux['target_android_architecture']}"
        )
        if status["discovered_unregistered_gguf"]:
            print("  Discovered unregistered GGUF files:")
            for p in status["discovered_unregistered_gguf"]:
                print(f"    - {p}")
    return 0


def run_ai_models_list(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    models = [m.to_dict() for m in orchestrator.models.registry.list_models()]
    discovered = [str(p) for p in orchestrator.models.registry.discover_local_gguf()]
    if as_json:
        print(json.dumps({"models": models, "discovered_gguf": discovered}, indent=2))
    else:
        if not models:
            print("No GGUF models registered yet. Register one with: zero ai models register <PATH>")
        else:
            print(f"Registered Local Models ({len(models)}):")
            for m in models:
                state = "LOADED" if m["loaded"] else "IDLE"
                print(
                    f"  {m['model_id']} | {m['name']} | {m['architecture']} ({m['quantization']}) | "
                    f"ctx={m['context_length']} | ~{m['estimated_ram_mb']}MB | {state} | {m['health_status']}"
                )
    return 0


def run_ai_models_register(
    model_path: str,
    name: str | None = None,
    ctx: int | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    try:
        record = orchestrator.models.registry.register_model(
            Path(model_path), name=name, context_override=ctx
        )
    except GgufFormatError as exc:
        if as_json:
            print(json.dumps({"error": str(exc)}, indent=2))
        else:
            print(f"[ERROR] {exc}")
        return 2

    if as_json:
        print(json.dumps({"model": record.to_dict()}, indent=2))
    else:
        print(f"Registered GGUF model {record.name} ({record.model_id})")
        print(
            f"  arch={record.architecture} | quant={record.quantization} | "
            f"ctx={record.context_length} | est_ram={record.estimated_ram_mb}MB"
        )
    return 0


def run_ai_models_inspect(model_ref: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    model = orchestrator.models.registry.get_model(model_ref)
    health = orchestrator.models.health_check(model.model_id)
    payload = {"model": model.to_dict(), "health": health}
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Model {model.name} ({model.model_id}):")
        print(f"  Path          : {model.file_path}")
        print(f"  Format / Arch : {model.format} / {model.architecture} ({model.quantization}) | supported={health['architecture_supported']}")
        print(f"  Context / RAM : {model.context_length} tokens / ~{model.estimated_ram_mb}MB (ram_ok={health['ram_budget_ok']})")
        print(f"  File Valid    : {health['file_exists']} | GGUF Header: {health['gguf_header_valid']} | Weights: {health['has_weights']}")
        print(f"  Runtime Ready : {health['runtime_available']} ({health['runtime_mode']})")
        if health.get("error"):
            print(f"  Note          : {health['error']}")
    return 0


def run_ai_models_test(model_ref: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    resp = orchestrator.models.test_model(model_ref)
    if as_json:
        print(json.dumps(resp.to_dict(), indent=2))
    else:
        if resp.ok:
            print(f"[OK:{resp.validation_status}] Model {resp.model_id} generated response in {resp.duration_ms}ms:")
            print(f"  {resp.text}")
            if resp.ram_usage:
                print(f"  RAM: {resp.ram_usage}")
        else:
            tag = resp.failure_category or resp.validation_status
            print(f"[{tag.upper()}] {resp.error}")
    return 0 if resp.ok else 2


def run_ai_infer(
    model_ref: str,
    prompt: str,
    system_prompt: str = "",
    max_tokens: int = 256,
    ctx: int | None = None,
    threads: int | None = None,
    timeout: int | None = None,
    temp: float = 0.2,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    resp = orchestrator.models.infer_model(
        model_ref=model_ref,
        prompt=prompt,
        system_prompt=system_prompt,
        max_tokens=max_tokens,
        temperature=temp,
        context_length=ctx,
        threads=threads,
        timeout_seconds=timeout,
    )
    if as_json:
        print(json.dumps(resp.to_dict(), indent=2))
    else:
        if resp.ok:
            print(f"[OK:{resp.validation_status}] {resp.model_id} ({resp.tokens_generated} tokens, {resp.duration_ms}ms):")
            print(resp.text)
        else:
            tag = (resp.failure_category or resp.validation_status).upper()
            print(f"[{tag}] {resp.error}")
    return 0 if resp.ok else 2


def run_ai_models_load(model_ref: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    res = orchestrator.models.load_model(model_ref)
    if as_json:
        print(json.dumps(res, indent=2))
    else:
        m = res["model"]
        print(f"Loaded {m['name']} ({m['model_id']}); threads={res['recommended_threads']}")
    return 0


def run_ai_models_unload(model_ref: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    unloaded = orchestrator.models.unload_model(model_ref)
    if as_json:
        print(json.dumps({"unloaded": unloaded}, indent=2))
    else:
        print(f"Unloaded models: {unloaded or 'none'}")
    return 0


def run_ai_providers(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    providers = orchestrator.providers.list_available_providers()
    if as_json:
        print(json.dumps({"providers": providers}, indent=2))
    else:
        print("ZERO Configured AI Providers:")
        for p in providers:
            active_mark = "*" if p.get("active") else " "
            if p["id"] == "ollama":
                print(
                    f"  {active_mark} ollama    | {p['name']} | endpoint={p['active_endpoint']} "
                    f"| remote_ok={p['remote_available']} local_ok={p['local_available']}"
                )
            else:
                print(
                    f"  {active_mark} llama.cpp | {p['name']} | available={p['available']} "
                    f"| registered_gguf={p['models_registered']}"
                )
    return 0


def run_ai_provider_status(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    status = orchestrator.providers.get_provider_status(probe_network=True)
    if as_json:
        print(json.dumps(status, indent=2))
    else:
        print("ZERO Active AI Provider Status:")
        print(
            f"  Active Provider : {status['active_provider']} "
            f"(endpoint={status['active_endpoint']}, selection={status['selection_mode']})"
        )
        print(
            f"  Fallback Policy : ollama_fallback={status['fallback_enabled']} ({status['fallback_endpoint']}) "
            f"| provider_fallback={status['fallback_provider'] or 'none'}"
        )
        for key, info in status["providers"].items():
            print(
                f"  - {key:<13}: available={info['available']} configured={info['configured']} "
                f"url={info['base_url'] or '(none)'} ver={info.get('version') or '-'}"
            )
    return 0


def run_ai_provider_set(
    provider_name: str,
    fallback_provider: str | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    try:
        status = orchestrator.providers.set_provider(provider_name, fallback_provider=fallback_provider)
    except ValueError as exc:
        if as_json:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        else:
            print(f"[ERROR] {exc}")
        return 2
    if as_json:
        print(json.dumps({"ok": True, "status": status}, indent=2))
    else:
        print(
            f"Active AI provider set to: {status['active_provider']} "
            f"(endpoint={status['active_endpoint']}, fallback={status['fallback_provider'] or 'none'})"
        )
    return 0
