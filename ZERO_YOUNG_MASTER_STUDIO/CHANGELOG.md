# Changelog

## [Unreleased] — OpenCode + Video Studio foundation
- Added project-scoped OpenCode configuration, production/editor/architecture/QA agents, and a video-remake skill.
- Added Windows PowerShell setup helper and local Ollama/OpenCode guide; model downloads remain explicit and manual.
- Added deterministic FFmpeg style profiles, a guarded video-remake CLI command, manifest output, and unit tests. This is color/edit processing, not generative video style transfer.

## [2.0.1] — 2026-12-12 (Phase 2 — Branching, Security & Packaging Stabilization)
### Security & Packaging
- **Python Packaging & Metadata (`pyproject.toml`, `core/config.py`, `sbom.json`):** Synchronized version `2.0.1` across Python, CycloneDX SBOM, `package.json`, CLI `--version`, and docs; added explicit package discovery for all 13 ZERO modules (`cli` through `integrations`) plus SQL migration (`memory/migrations/*.sql`) and prompt (`agents/prompts/*.md`) package data.
- **Executable Launchers & Ignore Safety (`./zero`, `ZERO_YOUNG_MASTER_STUDIO/zero`, `.gitignore`, `.env.example`):** Made launchers executable with working-directory-independent path resolution and excluded `.venv/`, `__pycache__/`, `node_modules/`, `dist/`, `build/`, SQLite runtime DB/WAL/SHM files, and `.zero_bridge_auth.json` from source control.
- **Architecture Studio HTML Escaping (`world/architecture_studio.py`):** Escaped all dynamic HTML text/title/list values in `_render_static_presentation_html` using `html.escape(..., quote=True)`.
- **Strict CLI Allowlists (`src/lib/cliParser.ts`, `cli/main.py`):** Enforced subcommand/flag allowlists, typed numeric range checks, enum allowlists, argument length limits, shell metacharacter blocking, and secret-flag rejection across both TypeScript and Python CLI boundaries while keeping tested `director produce` alias compatibility.
- **Express Bridge Hardening (`server.ts`, `src/server/security.ts`, `src/server/app.ts`):** Defaulted bind host to `127.0.0.1`, added scrypt-hashed first-run / env-token studio auth with HMAC-signed `HttpOnly` cookies, multi-hop `X-Forwarded-Proto` TLS handling, origin/CSRF checks, sliding-window rate limits, symlink confinement + sandbox CSP for `/api/artifact`, path-sanitized REST errors, and validated REST boundaries for `/api/projects`, `/api/agents`, and `/api/providers`.
- **Frontend Auth & CI/CD (`src/components/AuthGate.tsx`, `src/App.tsx`, `.github/workflows/ci.yml`):** Added in-memory session unlock/lock flow, clean `401` re-authentication recovery, and GitHub Actions CI checks for Python tests, wheel discovery, TypeScript checks, Vite build, and dependency audits.

## [2.0.0] — 2026-12-11 (MASTER UPGRADE 2.0 — Autonomous Production Ecosystem)
### Added
- **25-Agent Collaborating Organization (`agents/specialists.py`, `core/agent_orchestrator_v2.py`):**
  - Added 15 specialized agents across Research/Pedagogy, Direction, 3D/Architecture, Character, Music/Sound, Subtitles, VFX, QA, Licensing, Performance, and Recovery (`total_workforce = 25`, keeping 10 core directors backwards-compatible).
  - Implemented `ZeroAgentOrchestrator` with dependency-aware DAG execution, strict schema & permission validation, per-agent metrics in SQLite, and adaptive `MOBILE` (`workers=1`) vs `DESKTOP` concurrency.
- **14-Stage Autonomous Production Director (`director/production_director.py`):**
  - Natural-language prompt orchestration from `audience_analysis` through `review_and_shorts`, producing verified research JSON, script Markdown, 3D glTF, character cues, SMF MIDI, stem WAVs, Hebrew RTL/English SRT subtitles, shared timeline JSON, FFmpeg `.mp4`, Shorts pack, and educational course pack.
  - Added clean stage checkpointing (`--interrupt-after <stage>`), stage modification, and `resume_run` recovery.
- **Young Master 2.0, Music Studio, Shorts Autopilot 2.0 & Educational Course Engine:**
  - `character/intelligence.py`: 5 presentation styles + rule-based gaze/gesture/emphasis planner with strict validation against loaded rig clips and safe fallback.
  - `audio/music_studio.py`: Pure-Python SMF Format-1 `.mid` composer, 3 separated stems (`melody`, `bass`, `sfx`), mastered `.wav`, and real PCM RMS/peak dBFS + clipping analyzer.
  - `factory/shorts_autopilot.py`: 4-platform (`YouTube Shorts`, `Instagram Reels`, `TikTok`, `Facebook Reels`) 9:16 (`720x1280`) & 1:1 (`720x720`) MP4 renders, SVG thumbnails, caption safe areas, SHA-256 scene-hash caching, and mandatory `PENDING_REVIEW` (`public_publish_authorized: false`).
  - `learning/course_engine.py`: Structured courses, modules, SVG diagrams, interactive quizzes, adaptive complexity notes, and cited `verified_claims` separated from generated explanations.
- **World Templates & Architecture Studio Pro (`world/templates.py`, `world/architecture_studio.py`):**
  - 10 reusable 3D scene templates with glTF 2.0 export and SQLite `asset_registry` inspector.
  - Parametric 1–6 floor architectural builder with cutaway filter, `m`/`ft` unit conversion, `day`/`sunset`/`night` lighting presets, camera bookmarks, static `client_presentation.html`, and Reference Comparison ledger.
- **9-Category OSS Provider Catalog, Quality Center & Project Lifecycle (`integrations/providers/ecosystem_registry.py`, `quality/quality_center.py`, `core/project_manager.py`):**
  - Honest probe-backed catalog across `llm`, `tts`, `stt`, `music`, `image`, `video`, `3d`, `animation`, and `research` with code vs weight license separation.
  - `ZeroQualityCenter` checking dependencies, SQLite `PRAGMA quick_check`, glTF, WAV, MIDI, animation clips, timeline, and MP4 headers plus mandatory pre-repair snapshot backups and post-repair retests.
  - Extended `ProjectManager` with tags, archiving, duplication, version snapshots, JSON backup/restore, and storage sizing.
  - Upgraded 6-tab Web Studio UI (`Command Center`, `3D & Arch Pro`, `Agents (25)`, `Media & Learn`, `Providers & QA`, `Terminal`).

## [0.4.0] — 2026-12-10 (Full Studio — 3D Virtual HQ + glTF 2.0 + WAV & FFmpeg Video Factory)
### Added
- **Phase 4 3D Virtual Studio & glTF 2.0 Exporter (`world/studio_scene.py`, `agents/atlas.py`, `cli/commands/world.py`):**
  - Canonical 10-wing studio layout (`ZERO`..`PUBLISHER`) and continuity-locked `YOUNG_MASTER` character spec (`age: 28`, short black curly hair, glasses, goatee, blue and gold jacket, black shirt, dark trousers, sneakers).
  - Pure-Python binary-embedded `glTF 2.0` exporter (`03_studio_scene.gltf`) and `zero world export --name <file>` CLI command.
  - Interactive Three.js 3D Virtual Studio HQ WebGL viewport (`src/components/Studio3DViewport.tsx`) with camera presets, ECHO communication spline pulses, raycast station inspection, and software-WebGL frame pacing.
- **Phase 5 Offline Media & Video Factory (`factory/media_pipeline.py`, `agents/vox.py`, `agents/editor.py`, `agents/sentinel.py`):**
  - Pure-Python PCM 16-bit WAV audio bed synthesizer (`05_narration_cue.wav`) paired with Hebrew RTL-aware SRT subtitles.
  - Safe `ffmpeg` (`shell=False` allowlisted) 1280x720 H.264/AAC MP4 renderer (`06_studio_preview.mp4`) with graceful fallback when `ffmpeg` is absent.
  - Upgraded `SENTINEL` QA verification checking `.gltf` JSON schema, `RIFF/WAVE` headers, and MP4 `ftyp` headers on disk.
  - Confined `/api/artifact` media streaming/download route + inline `.mp4` / `.wav` / `.svg` / `.gltf` artifact previewer in the Web Studio UI.

## [0.3.0] — 2026-12-10 (Dual Ollama Deployment & Unified Provider Architecture)
### Added
- Multi-provider AI architecture (`integrations/providers/`): `AIProvider`, `OllamaProvider`, `LocalOllamaProvider` (experimental on Android), `RemoteOllamaProvider` (recommended primary path), `LlamaCppProvider`, `ProviderManager`, `ProviderHealthMonitor`, and `ProviderConfiguration`.
- Pure-stdlib HTTP/HTTPS Ollama REST client (`integrations/ollama/client.py`) covering `/api/version`, `/api/tags`, `/api/show`, `/api/ps`, `/api/chat`, `/api/generate`, `/api/embed` (with `/api/embeddings` fallback), `/api/pull` (explicit confirmation required), NDJSON streaming, cancellation, timeouts, retries, and `keep_alive=0` model unloading.
- Security controls: `validate_ollama_url` (HTTP/HTTPS only, metadata IP blocking, private vs public endpoint policy), `verify_tls: true` default, `SecretStore` (`0o600` file + `ZERO_OLLAMA_REMOTE_TOKEN` env var without plaintext in logs/JSON/SQLite), `redact_secret`/`redact_dict`, and `SlidingWindowRateLimiter`.
- SQLite migration `003_v030_dual_ollama.sql` adding `provider_settings`, `provider_health_events`, `memory_embeddings` (cosine-similarity `MemoryManager.semantic_search()`), and `echo_message_meta` (`correlation_id` tracking).
- Safe Ollama `tool_calls` routing strictly through `BaseAgent.invoke_tool()` and `ToolRegistry`, ECHO provider failure notifications, and resumable `collaborate_project(..., resume_collab_id=...)`.
- CLI commands: `zero ai providers`, `zero ai provider status|set`, and `zero ollama status|local status|remote status|remote configure|models|running|inspect|pull|test|chat|embeddings`.
- Documentation: `docs/OLLAMA_SETUP.md`, `docs/ANDROID_TERMUX.md`, and `docs/REMOTE_OLLAMA_SETUP.md`.

## [0.2.1] — 2026-12-10 (Real Local AI Inference Validation & Termux Readiness)
### Added
- `llama.cpp` runtime executable verification (`verify_executable()`), version detection, hardware acceleration capability probing (`cpu`, `arm64-neon`, `cuda`, `vulkan`, `opencl`), and per-inference host RAM & child RSS telemetry.
- Explicit 7-category model validation and failure diagnostics (`missing_executable`, `invalid_gguf_file`, `incompatible_architecture`, `insufficient_ram`, `model_loading_failed`, `inference_timeout`, `genuine_inference_ok`).
- `zero ai infer <MODEL> <PROMPT>` CLI command with configurable `--ctx`, `--threads`, `--timeout`, `--max-tokens`, and `--temp`.
- Strict role-level tool authorization (`BaseAgent.authorized_tools`), structured JSON output extraction, persistent `agent_memory` (`last_thought`, `thought_history`), and chained `NOVA -> ATLAS -> PIXEL -> SENTINEL -> ZERO` ECHO handoff validation with zero synthetic fallbacks.
- Android/Termux compatibility diagnostics (`get_android_termux_compatibility()`) in `zero ai status` and `zero doctor`.

## [0.2.0] — 2026-12-10 (Phase 3 — Local AI Intelligence Engine)
### Added
- Optional local `llama.cpp` inference adapter (`integrations/llm/llama_cpp_backend.py`) supporting `llama-cli` subprocess (`shell=False`) and `llama_cpp` Python bindings without auto-downloading models.
- Pure-Python GGUF v2/v3 header parser and RAM footprint estimator (`integrations/llm/gguf_inspector.py`), SQLite-backed `ModelRegistry`, and `ModelManager` with explicit runtime/model availability checks.
- Resource manager (`core/resource_manager.py`) tuned for 12GB Android/Termux environments: single-model loading by default, sequential execution, RAM budget checks, and low-memory recovery (unloading + turn trimming).
- Secure `ToolRegistry` (`core/tool_registry.py`) with input schema validation, role permission checks, thread-isolated timeouts, SQLite `tool_executions` auditing, and 6 safe local tools (`workspace_list_files`, `workspace_read_file`, `workspace_write_artifact`, `memory_search`, `ast_inspect_module`, `echo_send_message`) — zero unrestricted shell access.
- SQLite migration `002_phase3_intelligence.sql` and `MemoryManager` (`memory/memory_manager.py`) providing token-bounded conversation context windows and unified search across `agent_memory`, `project_memory`, `conversation_memory`, and `tasks`.
- Dedicated system prompt files (`agents/prompts/*.md`) for all 10 agents, `BaseAgent.think()` / `invoke_tool()`, and ECHO intelligent collaboration (`agent_request`, `agent_response`, `task_delegation`, `collaboration_sessions`).
- CLI commands: `zero ai status`, `zero ai models list|inspect|register|test|load|unload`, `zero agent think|execute`, `zero agents collaborate`, `zero memory inspect|search`, and upgraded `zero evolution inspect`.

## [0.1.0] — 2026-12-10 (Phase 1 & Phase 2 Foundation)
### Added
- `ZERO_YOUNG_MASTER_STUDIO` modular Python 3.11+ repository with zero mandatory external dependencies for core CLI execution.
- SQLite persistence engine (`memory/database.py`, `memory/migrations/001_initial.sql`) with WAL mode, foreign keys, `agent_memory`, `project_memory`, and `system_logs`.
- `TaskManager` implementing all 9 task states (`PENDING`, `PLANNING`, `ASSIGNED`, `RUNNING`, `WAITING`, `REVIEW`, `COMPLETED`, `FAILED`, `CANCELLED`) and mandatory output artifact verification on disk.
- `ECHO` multi-agent communication engine (`communication/message_bus.py`, `message_queue.py`, `history.py`) with structured messages, idempotency deduplication, and retries.
- Registered all 10 specialized agents (`ZERO`, `ECHO`, `NOVA`, `ATLAS`, `PIXEL`, `MOTION`, `VOX`, `EDITOR`, `SENTINEL`, `PUBLISHER`) with decoupled intelligence and behavior states.
- Executable `zero` CLI with `init`, `status`, `agents`, `echo`, `project`, `world`, `factory`, `evolution`, `doctor`, `logs`, `config`, and `help` commands.
- Unit, integration, and system test suites under `tests/`.
