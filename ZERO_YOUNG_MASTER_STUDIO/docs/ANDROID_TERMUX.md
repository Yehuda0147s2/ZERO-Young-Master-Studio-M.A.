# Android & Termux Deployment Guide

Official Ollama releases target **Linux, macOS, and Windows** — not native Android/Termux. Because of this platform constraint, ZERO treats **Local Ollama on Android/Termux as experimental** and recommends **Remote Ollama over a private network** as the primary runtime, with local **`llama.cpp`** as the offline Android fallback.

---

## 1. Recommended Setup on Android (Termux)

1. **Primary AI Path — Remote Ollama:**
   Run Ollama on your desktop, laptop, or home server and connect Termux over Tailscale, WireGuard, or a trusted private LAN.
   ```bash
   export ZERO_OLLAMA_REMOTE_TOKEN="your-proxy-token"   # optional if using reverse proxy auth
   ./zero ollama remote configure \
     --url http://100.64.0.10:11434 \
     --model qwen2.5:7b \
     --token-env ZERO_OLLAMA_REMOTE_TOKEN
   ./zero ai provider set remote-ollama
   ./zero ollama remote status
   ```

2. **Experimental Local Ollama (`127.0.0.1:11434`):**
   - ZERO probes loopback `http://127.0.0.1:11434` and checks for a local `ollama` binary without crashing if neither exists.
   - `LocalOllamaProvider` explicitly sets `experimental=True` and skips cleanly when unreachable.
   - Only use local Ollama on Android if you have a verified compatible runtime (e.g., proot-distro / custom build) running locally on `127.0.0.1:11434`.

3. **Offline On-Device Path — `llama.cpp` (GGUF):**
   When traveling without network access to your host machine, switch cleanly to local `llama.cpp`:
   ```bash
   pkg install clang cmake git python
   # Build llama.cpp in Termux, then register a quantized GGUF model (Q4_K_M recommended for 12 GB RAM)
   export ZERO_LLAMA_BIN="$HOME/llama.cpp/build/bin/llama-cli"
   ./zero ai provider set llama.cpp
   ./zero ai models register assets/models/qwen2.5-3b-instruct-q4_k_m.gguf
   ./zero ai models test <MODEL_ID>
   ./zero agent think NOVA "Summarize offline capabilities"
   ```

---

## 2. Android Memory & Battery Safety

- Keep `sequential_inference: true` in `config/providers.json` and `single_model_mode` active on 12 GB Android devices so ZERO never loads multiple large models simultaneously.
- Use `Q4_K_M` or `Q4_0` quantizations (`<= 4B` parameters) for local on-device inference, and reserve `7B+` models for Remote Ollama.
- Run `./zero doctor` and `./zero ollama status` at any time to verify Termux storage, RAM headroom, active provider, and endpoint health.
