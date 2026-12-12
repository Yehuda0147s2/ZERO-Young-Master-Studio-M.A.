# Ollama Setup & Dual Deployment Guide

ZERO v0.3.0 supports **Dual Ollama Deployment** alongside independent local **`llama.cpp`** GGUF inference through a unified `AIProvider` interface (`ProviderManager`). All 10 agents, `ECHO` coordination, and SQLite memory/embeddings work identically regardless of which provider backend is active.

---

## 1. Provider Comparison

| Provider / Endpoint | Status | Transport & Security | Best For |
| --- | --- | --- | --- |
| **Remote Ollama** (`remote-ollama`) | **Primary Recommended** | Private LAN, Tailscale/WireGuard VPN, or HTTPS reverse proxy with Bearer token | Desktop/workstation/home GPU server serving ZERO on Android or thin clients |
| **Local Ollama** (`local-ollama`) | **Experimental** | Loopback HTTP (`http://127.0.0.1:11434`) | Hosts with a native `ollama` binary/service (experimental on Android/Termux) |
| **Local `llama.cpp`** (`llama.cpp`) | **Independent Offline** | Direct local CLI (`llama-cli`) or `llama-cpp-python` on GGUF files | Offline single-device inference on Android Termux or Linux without Ollama |

---

## 2. Configuration File (`config/providers.json`)

`config/providers.json` is stored locally (gitignored) and **never contains tokens or passwords**. Auth tokens live only in `ZERO_OLLAMA_REMOTE_TOKEN` or `.secrets/ollama_remote.json` (`chmod 0600`).

Example `config/providers.json`:

```json
{
  "provider": "ollama",
  "fallback_provider": null,
  "sequential_inference": true,
  "agent_providers": {},
  "ollama": {
    "deployment": "both",
    "active_endpoint": "remote",
    "selection_mode": "preferred",
    "fallback_enabled": false,
    "fallback_endpoint": null,
    "embedding_model": "nomic-embed-text:latest",
    "local": {
      "enabled": true,
      "base_url": "http://127.0.0.1:11434",
      "default_model": "qwen2.5:3b",
      "verify_tls": false,
      "ca_bundle_path": "",
      "timeout_seconds": 120,
      "max_retries": 1,
      "rate_limit_rpm": 240,
      "allow_insecure_http": false,
      "allow_public_remote": false,
      "experimental_android": true
    },
    "remote": {
      "enabled": true,
      "base_url": "https://gpu-box.tailnet.ts.net",
      "default_model": "qwen2.5:7b",
      "verify_tls": true,
      "ca_bundle_path": "",
      "timeout_seconds": 120,
      "max_retries": 2,
      "rate_limit_rpm": 60,
      "allow_insecure_http": false,
      "allow_public_remote": false,
      "experimental_android": false
    }
  }
}
```

### Selection & Fallback Behavior

- **Explicit-only fallback:** By default, `fallback_enabled` is `false` and `fallback_provider` is `null`. ZERO will **not** silently fall back between remote Ollama, local Ollama, or `llama.cpp` unless you explicitly configure fallback.
- **Sequential inference:** `sequential_inference: true` serializes heavy model calls under a lock and unloads idle Ollama models (`keep_alive=0`) when switching models to stay within memory limits.

---

## 3. CLI Command Cheat Sheet

```bash
# Provider discovery and switching
./zero ai providers
./zero ai provider status
./zero ai provider set ollama          # Use configured Ollama deployment
./zero ai provider set remote-ollama   # Switch directly to Remote Ollama
./zero ai provider set local-ollama    # Switch to Experimental Local Ollama
./zero ai provider set llama.cpp       # Switch to local GGUF llama.cpp

# Dual Ollama status & remote setup
./zero ollama status
./zero ollama local status
./zero ollama remote status
./zero ollama remote configure \
  --url http://192.168.1.50:11434 \
  --model qwen2.5:3b \
  --token-env ZERO_OLLAMA_REMOTE_TOKEN

# Models, live VRAM state, inspection, pull (explicit confirmation required)
./zero ollama models --mode remote
./zero ollama running --mode remote
./zero ollama inspect qwen2.5:3b
./zero ollama pull qwen2.5:3b --yes

# Structured verification, chat, and SQLite embeddings
./zero ollama test qwen2.5:3b
./zero ollama chat qwen2.5:3b "Explain ZERO's multi-agent architecture" --stream
./zero ollama embeddings nomic-embed-text:latest "Studio 3D pipeline" --store-key studio_3d

# Agents & ECHO over the active provider
./zero agent think NOVA "Research open-source 3D tooling"
./zero agents collaborate <PROJECT_ID>
./zero agents collaborate <PROJECT_ID> --resume <COLLAB_ID>
```

---

## 4. Recommended Open-Source Models

- **Mobile / Low-RAM or CPU Hosts (2–4 GB):** `qwen2.5:3b`, `llama3.2:3b`, `phi3:mini`
- **Workstation / Remote GPU (6–12+ GB VRAM):** `qwen2.5:7b`, `qwen2.5-coder:7b`, `llama3.1:8b`, `mistral:7b`
- **Embeddings (`memory_embeddings`):** `nomic-embed-text:latest`, `mxbai-embed-large:latest`
