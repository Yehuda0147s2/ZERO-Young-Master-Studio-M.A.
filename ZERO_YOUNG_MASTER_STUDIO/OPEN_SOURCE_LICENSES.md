# Open-Source Licenses & Dependency Audit

**Project:** ZERO — YOUNG MASTER STUDIO (`0.2.0-phase3`)  
**Policy:** Open-source-only, local-first, zero proprietary SDKs, zero mandatory cloud services, zero hidden telemetry.

## Core Runtime (Zero-External-Dependency Mode)

The Phase 1–3 CLI, SQLite storage, GGUF binary header parser, secure tool registry, memory manager, ECHO message bus, and agent orchestration execute directly on **Python 3.11+ Standard Library** so the system operates reliably on Android Termux (12GB RAM) and restricted offline environments without requiring native compiler toolchains.

| Component | License | Commercial Use | Redistribution | Runtime Compatibility | Notes |
| --- | --- | --- | --- | --- | --- |
| Python 3.11+ | PSF License 2.0 | Permitted | Permitted | Linux, Termux, macOS, Windows | Primary backend runtime |
| SQLite 3 (stdlib `sqlite3`) | Public Domain | Permitted | Permitted | Cross-platform, Termux | Local ACID persistence |
| Git | GPL-2.0 | Permitted (CLI tool) | N/A (external CLI) | Cross-platform, Termux | Version control & checkpoints |

## Optional / Phase 3–8 Verified Open-Source Dependencies

Install only when enabling the corresponding phase modules (`requirements.txt` / `pyproject.toml`):

| Package | Version Pin | License | Commercial Use | Security & Maintenance | Purpose |
| --- | --- | --- | --- | --- | --- |
| `typer` | `>=0.12.0` | MIT | Permitted | Active | Enhanced CLI formatting (falls back to stdlib `argparse` if absent) |
| `pydantic` | `>=2.6.0` | MIT | Permitted | Active | Strict runtime schema validation (optional enhancement) |
| `SQLAlchemy` | `>=2.0.25` | MIT | Permitted | Active | Optional ORM layer over SQLite |
| `pytest` | `>=8.0.0` | MIT | Permitted | Active | Test runner (`unittest` compatible) |
| `ruff` | `>=0.3.0` | MIT | Permitted | Active | Static linter & formatter |
| `mypy` | `>=1.8.0` | MIT | Permitted | Active | Static type checker |
| `llama.cpp` (external CLI) | MIT | Permitted | Permitted | Active | Phase 3 optional local GGUF inference (`llama-cli`) |
| `llama-cpp-python` (optional) | MIT | Permitted | Permitted | Active | Phase 3 optional Python inference binding |
| `whisper.cpp` (external) | MIT | Permitted | Permitted | Active | Phase 5 local speech recognition |
| `piper` (external) | MIT | Permitted | Permitted | Active | Phase 5 local neural TTS |
| `ffmpeg` (external) | LGPL-2.1 / GPL | Permitted | Verify build flags | Active | Phase 5 video/audio rendering |
| `Three.js` (planned Phase 4) | MIT | Permitted | Permitted | Active | 3D ZERO WORLD viewport |
| `Blender` (external Phase 4) | GPL-3.0 | Permitted | Permitted | Active | 3D GLB/GLTF digital humans |

## Model Weight Licensing Policy

No LLM, TTS, or STT model weights are bundled or auto-downloaded. Users must verify model-weight licenses (e.g., Apache-2.0, MIT, Llama Community License) before registering models in the Phase 3 local model registry.
