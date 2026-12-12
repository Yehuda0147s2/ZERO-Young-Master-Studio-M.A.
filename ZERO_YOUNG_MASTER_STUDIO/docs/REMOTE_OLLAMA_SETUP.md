# Remote Ollama Private Network & TLS Guide

Connecting ZERO (on Android Termux or another workstation) to a **Remote Ollama** host gives agents full workstation/GPU speed while keeping all orchestration, task validation, ECHO messaging, and SQLite memory local to ZERO.

---

## 1. Security Warning — Never Expose Raw Ollama Publicly

Ollama's built-in HTTP server does **not** enforce authentication by default.
- **NEVER** bind `0.0.0.0:11434` directly onto a public internet IP without a firewall and authenticated TLS reverse proxy.
- **DO** restrict Ollama to:
  1. A **private VPN mesh** (Tailscale `100.64.0.0/10` / `*.ts.net` or WireGuard `10.x` / `192.168.x`), OR
  2. A **local trusted LAN** behind your router firewall, OR
  3. An **HTTPS reverse proxy** (Caddy or Nginx) enforcing Bearer token authentication and TLS (`verify_tls: true`).

ZERO's URL validator (`validate_ollama_url`) actively blocks:
- Non-HTTP(S) schemes (`file://`, `ftp://`, etc.)
- Credentials embedded directly in URLs (`https://user:pass@host`)
- Link-local / cloud metadata IPs (`169.254.0.0/16`)
- Unencrypted (`http://`) or unauthenticated public IP addresses

---

## 2. Host Setup Options

### Option A: Tailscale / WireGuard Private Mesh (Recommended Simplicity)

On the GPU host (Linux/macOS/Windows):
```bash
# Bind Ollama only to the Tailscale interface IP (replace with your host Tailscale IP)
export OLLAMA_HOST="100.64.0.10:11434"
ollama serve
```

On the ZERO client:
```bash
./zero ollama remote configure \
  --url http://100.64.0.10:11434 \
  --model qwen2.5:7b
./zero ollama remote status
./zero ollama test qwen2.5:7b
```

### Option B: Caddy HTTPS Reverse Proxy + Bearer Auth

Keep Ollama bound only to localhost on the host (`OLLAMA_HOST=127.0.0.1:11434`), and terminate TLS + Bearer token auth in Caddy:

```caddyfile
ollama.internal.lan {
    @unauthorized {
        not header Authorization "Bearer {$OLLAMA_BEARER_TOKEN}"
    }
    respond @unauthorized 401
    reverse_proxy 127.0.0.1:11434
}
```

On the ZERO client:
```bash
export ZERO_OLLAMA_REMOTE_TOKEN="$OLLAMA_BEARER_TOKEN"
./zero ollama remote configure \
  --url https://ollama.internal.lan \
  --model qwen2.5:7b \
  --token-env ZERO_OLLAMA_REMOTE_TOKEN
```
ZERO enforces `verify_tls: true` by default on HTTPS endpoints (or specify `ca_bundle_path` in `config/providers.json` for a private CA certificate).

---

## 3. Verifying & Troubleshooting Connection

```bash
# Check configuration, auth source, TLS policy, latency, and /api/version
./zero ollama remote status

# List models hosted on the remote machine
./zero ollama models --mode remote

# Test structured JSON inference round-trip
./zero ollama test qwen2.5:7b --mode remote
```

### Secret Handling Guarantees
- Tokens passed via `--token-env` or interactive `--prompt-token` are stored in `.secrets/ollama_remote.json` with `0600` file permissions (`0700` directory), or read dynamically from `ZERO_OLLAMA_REMOTE_TOKEN`.
- Inline secret flags (e.g. passing raw tokens on shell command lines or web console inputs) are intentionally unsupported/blocked to prevent shell history leakage.
- All logs, CLI outputs, and SQLite health events run through `redact_secret()` / `redact_dict()`.
