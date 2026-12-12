# AGENTS.md — Universal Coding-CLI Guide for ZERO — YOUNG MASTER STUDIO (v2.0.0)

This repository is engineered to be developed, inspected, upgraded, and maintained seamlessly by any open or local coding CLI (`OpenCode`, `Claude Code`, `Gemini CLI`, `Codex CLI`).

## Mandatory Engineering Workflow

Every change — feature upgrade, bug fix, or refactor — must follow this loop strictly:

1. **DISCOVER** — Inspect `git status`, `git log`, relevant modules, SQLite schema (`memory/migrations/`), and run existing tests before editing.
2. **PLAN** — Break changes into verifiable stages respecting module boundaries, backward compatibility, and `MOBILE` vs `DESKTOP` resource profiles.
3. **IMPLEMENT** — Write complete, type-safe, parameterized code (`shell=False`, path confinement, schema checks). Never leave placeholders, stub outputs, or hardcoded secrets.
4. **TEST** — Add unit + integration tests exercising both happy paths and negative/edge paths (`node --test` + `python3 -m unittest`). Never claim pass status without observed execution.
5. **REVIEW** — Verify diffs, check license boundaries (OSS source code vs model weight terms), confirm no secrets or fake files were written, and verify WebGL/UI rendering cleanly.
6. **DOCUMENT** — Keep `README.md`, `CHANGELOG.md`, `ZERO_EVOLUTION.md`, `TASKS.md`, and `TESTING.md` synchronized with reality.
7. **COMMIT** — Create a clean, atomic git commit inside `ZERO_YOUNG_MASTER_STUDIO/` with a descriptive versioned message.

## Core Architectural Invariants

- **10 Core Directors + 15 Specialists (25 Agents):** Core `agents` table must always keep the 10 directors (`ZERO`, `ECHO`, `NOVA`, `ATLAS`, `PIXEL`, `MOTION`, `VOX`, `EDITOR`, `SENTINEL`, `PUBLISHER`). The 15 specialist workforce agents live in `specialist_agents` (`agents/specialists.py`) mapped to parent directors.
- **No Unsolicited Model Downloads:** Never auto-download GGUF files, Ollama weights, Stable Diffusion checkpoints, or large binaries. Missing optional runtimes (`ollama`, `llama-cli`, `blender`, `piper`, `whisper`, `fluidsynth`) must degrade honestly with clear compatibility status.
- **Strict Human Publish Gate:** `public_publish_authorized` must always default to `False` (`PENDING_REVIEW` / `PENDING_CLIENT_APPROVAL`).
- **Animation Clip Validation:** `CharacterIntelligenceController` must reject animation clips not present in loaded rig clips (`DEFAULT_LOADED_RIG_CLIPS`) and explicitly log fallback reasons.
- **Backup-Before-Repair:** `ZeroQualityCenter.repair_project_with_backup()` must copy project artifacts to `projects/<pid>/backups/` before modifying files and run mandatory post-repair retests.
- **Device Profiles:** Respect `ZERO_DEVICE_PROFILE=MOBILE` (sequential execution, `workers=1`, lower poly/ffmpeg presets) vs `DESKTOP` (bounded parallelism).
