# ZERO — YOUNG MASTER STUDIO (`v2.0.0`)

**Autonomous Multi-Agent Creative Ecosystem | Full Studio & CLI Edition**  
**Creator:** YOUNG MASTER STUDIO M.A.  
**Policy:** 100% open-source-first, offline-capable CLI core, zero automatic model downloads, human-in-the-loop review gates (`public_publish_authorized: false`).

ZERO 2.0 evolves ZERO from a 10-agent CLI studio into an integrated **25-agent autonomous production ecosystem** (`10 Core Directors + 15 Specialist Agents`) capable of turning a single natural-language request into an end-to-end 14-stage educational video, Hebrew RTL/English subtitles, original SMF MIDI + multi-stem `.wav` soundtrack, 3D glTF scene templates, interactive multi-floor architectural visualizations, vertical Shorts packs, and adaptive educational courses.

## Quick Start (Linux / macOS / Android Termux)

```bash
cd ZERO_YOUNG_MASTER_STUDIO
chmod +x zero

# 1. Initialize SQLite database (migrations 001..004) and register all 25 agents
./zero init

# 2. Check workforce (10 Core + 15 Specialists), device profile (MOBILE/DESKTOP), and diagnostics
./zero doctor
./zero agents workforce

# 3. Single-prompt 14-stage Production Director (Hebrew RTL or English)
./zero director run "Create a Hebrew educational video about artificial intelligence with three shorts"

# 4. Simulate clean checkpoint interruption & resume recovery
./zero director run "Explain solar microgrids" --interrupt-after visual_specifications
./zero director resume <RUN_ID>

# 5. Compose original SMF MIDI + stem-separated WAVs + loudness check
./zero music compose "Quantum Mechanics" --mood tech_focus --duration 12

# 6. Generate 4-platform vertical Shorts (9:16) with scene-hash reuse & PENDING_REVIEW gate
./zero shorts generate <PROJECT_ID>

# 7. Generate educational course curriculum, SVG concept diagrams & quizzes
./zero learn course "Neural Networks" --difficulty intermediate

# 8. Export any of 10 3D scene templates or generate Architecture Studio Pro model + client HTML
./zero world templates
./zero world export-template classroom
./zero arch demo --name "Civic Learning Pavilion" --floors 3 --unit m --lighting sunset --cutaway

# 9. Inspect 9-category OSS provider catalog, run quality audit & backup-before-repair
./zero providers catalog --probe
./zero quality audit --project <PROJECT_ID>
./zero quality repair <PROJECT_ID>
```

## Web Studio UI (`http://localhost:3000`)

Launch the local Express/Vite Studio (`npm run dev` on port 3000):

- **Command Center** — 1-click prompt execution, Hebrew RTL preset, interrupt/resume checkpoint test, 14-stage progress stepper, inline media previewer (`.mp4`, `.wav`, `.svg`, `.mid`, `.json`/`.md`), and full Project Lifecycle Manager (search, tag, archive, duplicate, snapshot version, JSON backup/restore).
- **3D & Arch Pro** — Single-context Three.js WebGL viewport switching live between **Studio HQ + Young Master 2.0** (5 presentation styles + validated clip pose kinematics), **10 Scene Templates** + Visual Asset Inspector, and **Architecture Studio Pro** (1–6 floors cutaway, `m`/`ft` unit toggle, `day`/`sunset`/`night` lighting, camera bookmarks, static HTML export, Reference Comparison ledger).
- **Agents (25)** — Full 10 Core Directors + 15 Specialist Agents registry with schema contracts, execution metrics, `MOBILE`/`DESKTOP` concurrency limits, and persistent ECHO Bus history.
- **Media & Learn** — Music Composer & WAV/MIDI PCM analyzer, Shorts Autopilot 2.0 (9:16/1:1 `<video>` previews with `PENDING_REVIEW` lock), and interactive Educational Course Viewer with quizzes and factual-claim separation.
- **Providers & QA** — 9-category open-source Provider Catalog (OSS code vs weight licenses), Dual Ollama / `llama.cpp` configuration, Quality Center audits, and backup-before-repair + mandatory retest.

## Documentation

- [Agents & 25-Agent Hierarchy](AGENTS.md)
- [Architecture Specification](PROJECT_ARCHITECTURE.md)
- [Development Plan](DEVELOPMENT_PLAN.md)
- [Tasks Breakdown](TASKS.md)
- [Testing Guide](TESTING.md)
- [Provider Ecosystem (9 Categories)](PROVIDERS.md)
- [Third-Party Licenses](THIRD_PARTY_LICENSES.md)
- [Changelog](CHANGELOG.md)
- [ZERO Evolution Log](ZERO_EVOLUTION.md)
