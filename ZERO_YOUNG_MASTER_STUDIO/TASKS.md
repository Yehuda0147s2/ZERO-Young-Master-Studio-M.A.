# TASKS.md — ZERO 2.0 Verification & Backlog Ledger

## OpenCode + Video Studio development branch (validation pending)
- [x] Add project OpenCode config, specialist agents, and video-remake skill.
- [x] Add Windows setup helper and local Ollama/OpenCode instructions without automatic model downloads.
- [x] Add deterministic FFmpeg style catalog, output manifest, and CLI commands (`factory styles`, `factory remake`).
- [x] Add unit tests for style catalog, invalid styles, source overwrite protection, and output-directory confinement.
- [ ] Run the complete Python test suite and Windows smoke tests on a Windows host; no test pass is claimed yet.
- [ ] Add optional ComfyUI, Whisper.cpp, Blender, and OpenCV adapters after runtime capability probes and license checks.
- [ ] Add a renderer-independent multi-shot timeline/EDL schema and scene-level style-transfer workflows.

## Verified v2.0.1 Phase 2 (Branching, Security & Packaging)
- [x] Stabilization branch `zero-2.0.1-stabilization` created inside `ZERO_YOUNG_MASTER_STUDIO/` preserving `main`
- [x] Synchronized `2.0.1` metadata across `pyproject.toml`, `core/config.py`, `sbom.json`, `package.json`, `README.md`, and CLI `--version`
- [x] Complete `setuptools` discovery for all 13 Python packages + `memory/migrations/*.sql` + `agents/prompts/*.md` package data
- [x] Executable `zero` launchers working from root and external working directories + hardened `.gitignore` & `.env.example`
- [x] `html.escape(..., quote=True)` escaping across all dynamic values in `ArchitectureStudioPro._render_static_presentation_html`
- [x] Strict subcommand/option/range/length allowlists in both `src/lib/cliParser.ts` and `cli/main.py`
- [x] Express bridge hardcoded to `127.0.0.1` default, scrypt + HMAC `HttpOnly` auth, origin checks, rate limiting, security headers, symlink/CSP artifact confinement, and validated `/api/projects`, `/api/agents`, `/api/providers` boundaries
- [x] Frontend `AuthGate` session management (`401` auto-lock recovery, cookie-backed media streaming, zero `localStorage` tokens)
- [x] GitHub Actions workflow `.github/workflows/ci.yml` and regression tests in Python & TypeScript

## Verified v2.0.0 Deliverables
- [x] SQLite migration `004_v200_ecosystem.sql` (10 new ecosystem tables)
- [x] `ZeroAgentOrchestrator` DAG execution, schema validation, and `MOBILE` (`workers=1`) vs `DESKTOP` concurrency
- [x] 15 Specialist Workforce agents synchronized alongside 10 Core directors (25 total)
- [x] 14-stage `ZeroProductionDirector` (`director run`, `resume`, `list`, `show`, `modify`) with Hebrew RTL support
- [x] `CharacterIntelligenceController` with 5 styles and strict `DEFAULT_LOADED_RIG_CLIPS` enforcement
- [x] `MusicAudioStudio` SMF Type-1 `.mid` + 3 WAV stems + master mix + PCM loudness/clipping inspection
- [x] `ShortsAutopilot` generating real 9:16 / 1:1 FFmpeg MP4s, SVGs, scene hash caching & `PENDING_REVIEW` gate
- [x] `EducationalCourseEngine` with modules, quizzes, SVG diagrams, adaptive notes & verified factual claims
- [x] `WorldTemplateBuilder` (10 reusable 3D templates + glTF export + `asset_registry`)
- [x] `ArchitectureStudioPro` (1–6 floors, cutaway, `m`/`ft`, `day`/`sunset`/`night`, bookmarks, static HTML, Reference Comparison)
- [x] `ZeroProviderRegistry` across all 9 categories with OSS code vs weight license transparency
- [x] `ZeroQualityCenter` audits + mandatory backup-before-repair + mandatory post-repair retest
- [x] Extended `ProjectManager` lifecycle (`search`, `tag`, `duplicate`, `archive`, `version`, `backup`, `restore`)
- [x] Command Center + 3D & Arch Pro + Media & Learn + Agents (25) + Providers & QA React Studio UI
- [x] Complete test coverage & live Chromium Playwright verification
