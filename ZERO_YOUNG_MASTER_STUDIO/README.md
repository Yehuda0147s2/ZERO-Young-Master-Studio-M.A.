# ZERO — YOUNG MASTER STUDIO (`v2.0.1`)

**Autonomous Multi-Agent Creative Ecosystem | Full Studio & CLI Edition**  
**Creator:** YOUNG MASTER STUDIO M.A.  
**Policy:** 100% open-source-first, offline-capable CLI core, zero automatic model downloads, human-in-the-loop review gates (`public_publish_authorized: false`).

ZERO `2.0.1` stabilizes the 25-agent creative ecosystem (`10 Core Directors + 15 Specialist Agents`) with hardened Python packaging (`setuptools` discovery across all 13 active packages + SQL migrations + prompt markdown data), strict TypeScript/Python CLI argument allowlists, localhost-bound Express bridge authentication, cookie-backed artifact media security, HTML presentation escaping, and automated CI workflows.

## Windows + OpenCode (Local Models)

See [OPENCODE_WINDOWS.md](OPENCODE_WINDOWS.md) for the complete Windows setup. The optional helper is:

```powershell
.\ZERO_YOUNG_MASTER_STUDIO\scripts\setup-opencode-windows.ps1 -InstallOllama -InstallOpenCode
```

From the repository root, start `opencode`. Ollama models are discovered locally; choose one already installed with `/models`. ZERO does not download model weights automatically.

Video style tools:

```powershell
python .\ZERO_YOUNG_MASTER_STUDIO\zero factory styles
python .\ZERO_YOUNG_MASTER_STUDIO\zero factory remake "C:\Media\source.mp4" --style cinematic
```

These initial looks are deterministic FFmpeg color/edit treatments. Generative video transformation requires a separately installed and configured local workflow. Outputs remain in `ZERO_YOUNG_MASTER_STUDIO/output/` and require human review.

## Linux Installation (Python CLI Core)

```bash
cd ZERO_YOUNG_MASTER_STUDIO
chmod +x zero

# Optional: editable or wheel install in a clean Python 3.11+ virtualenv
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip build setuptools
python3 -m pip install -e .

# Run from repo root, parent workspace (./zero), or any working directory
./zero --version   # -> ZERO — YOUNG MASTER STUDIO 2.0.1
./zero init
./zero doctor
```

## Quick Start CLI

```bash
# 1. Check workforce (10 Core + 15 Specialists), device profile (MOBILE/DESKTOP), and diagnostics
./zero agents workforce

# 2. Single-prompt 14-stage Production Director (Hebrew RTL or English)
./zero director run "Create a Hebrew educational video about artificial intelligence with three shorts"

# 3. Simulate clean checkpoint interruption & resume recovery
./zero director run "Explain solar microgrids" --interrupt-after visual_specifications
./zero director resume <RUN_ID>

# 4. Compose original SMF MIDI + stem-separated WAVs + loudness check
./zero music compose "Quantum Mechanics" --mood tech_focus --duration 12

# 5. Generate 4-platform vertical Shorts (9:16) with scene-hash reuse & PENDING_REVIEW gate
./zero shorts generate <PROJECT_ID>

# 6. Generate educational course curriculum, SVG concept diagrams & quizzes
./zero learn course "Neural Networks" --difficulty intermediate

# 7. Export any of 10 3D scene templates or generate Architecture Studio Pro model + client HTML
./zero world templates
./zero world export-template classroom
./zero arch demo --name "Civic Learning Pavilion" --floors 3 --unit m --lighting sunset --cutaway

# 8. Inspect 9-category OSS provider catalog, run quality audit & backup-before-repair
./zero providers catalog --probe
./zero quality audit --project <PROJECT_ID>
./zero quality repair <PROJECT_ID>
```

## Development Startup & Web Studio UI (`http://127.0.0.1:3000`)

From the parent workspace root containing `package.json` and `server.ts`:

```bash
npm install
npm run dev     # Starts Express CLI bridge + Vite dev middleware on http://127.0.0.1:3000
npm run build   # Production Vite bundle -> dist/
npm run start   # Serves built dist/ via Node (tsx / compiled server)
```

## Authentication & Local Security Configuration (`v2.0.1`)

- **Network binding:** Express binds strictly to `127.0.0.1` by default (`resolveBindHost()`). Only set `ZERO_HOST` / `HOST` explicitly when deploying behind a reverse proxy.
- **Bridge authentication:** Protected `/api/*` endpoints require a signed `HttpOnly` session cookie (`zero_bridge_session`) or `Authorization: Bearer <session-token>` issued by `/api/auth/setup` or `/api/auth/login`. Tokens are kept in React memory only (never `localStorage`).
- **First-run setup vs env passcode:**
  - If `ZERO_BRIDGE_TOKEN` is unset on initial startup, open the web UI to claim an initial passcode (minimum 6 characters). The salted scrypt hash is stored atomically in `.zero_bridge_auth.json` (`0600`), preventing repeated claim attempts (`409 Conflict`).
  - Alternatively, export `ZERO_BRIDGE_TOKEN` in the server environment to bypass local file claiming.
- **Security headers & Origin protection:** Every response includes `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-origin`, `Permissions-Policy`, and a strict `Content-Security-Policy`. Cookie-authenticated state mutations validate `Origin` / `Referer` allowlists.
- **HTML & Artifact confinement:** `GET /api/artifact` checks both lexical path confinement and `fs.realpathSync()` symlink resolution against `projects/` and `output/`, serving `.html` and `.svg` artifacts with `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; sandbox`. `ArchitectureStudioPro._render_static_presentation_html` escapes all dynamic values via `html.escape(..., quote=True)`.

## Supported Environment Variables

See `.env.example` and `ZERO_YOUNG_MASTER_STUDIO/.env.example`:

- `ZERO_HOME`: Studio root path (defaults to `ZERO_YOUNG_MASTER_STUDIO`).
- `ZERO_HOST` / `HOST`: Express bind host (default `127.0.0.1`).
- `PORT`: Express port (default `3000`).
- `ZERO_BRIDGE_TOKEN`: Optional explicit passcode overriding first-run `.zero_bridge_auth.json` setup.
- `ZERO_SESSION_SECRET`: Optional HMAC signing secret for bridge sessions (auto-generated random 32-byte key if unset).
- `ZERO_ALLOWED_ORIGINS`: Comma-separated extra allowed origins behind reverse proxies.
- `ZERO_OLLAMA_REMOTE_URL` / `ZERO_OLLAMA_REMOTE_TOKEN`: Remote Ollama endpoint & secret bearer token (never logged).
- `ZERO_MAX_RAM_MB`, `ZERO_MAX_CONCURRENT_AGENTS`, `ZERO_LLAMA_BIN`, `ZERO_LLM_MODEL_PATH`: Resource & local `llama.cpp` runtime controls.

## Bridge REST API Endpoints

- `GET /api/health` — Public health, `2.0.1` version, and auth setup status (`envConfigured`, `setupRequired`).
- `GET /api/auth/status`, `POST /api/auth/setup`, `POST /api/auth/login`, `POST /api/auth/logout` — Studio bridge authentication lifecycle.
- `GET /api/snapshot` — Authenticated full Studio snapshot.
- `GET /api/projects`, `POST /api/projects`, `GET /api/projects/:projectId`, `POST /api/projects/:projectId/run`, `POST /api/projects/:projectId/tags`, `POST /api/projects/:projectId/archive` — Validated project lifecycle REST endpoints.
- `GET /api/agents`, `POST /api/agents/run`, `POST /api/agents/:agentId/run`, `POST /api/agents/:agentId/think` — Validated agent workforce and reasoning endpoints.
- `GET /api/providers`, `POST /api/providers/active` — Provider catalog and switching endpoints.
- `GET /api/world`, `GET /api/artifact`, `POST /api/cli` — Studio 3D state, cookie-authenticated artifact streaming/downloads, and strict allowlisted CLI bridge.

## Test & Verification Commands

```bash
# Python unit, integration & system tests
python3 -m unittest discover -s ZERO_YOUNG_MASTER_STUDIO/tests -t ZERO_YOUNG_MASTER_STUDIO -v

# TypeScript CLI allowlist, security, and frontend helper tests
npx tsx --test src/lib/*.test.ts src/server/*.test.ts

# TypeScript type check and production Vite bundle
npm run lint
npm run build
```

## Known Limitations

- Minimal Python environments lacking `pip`, `setuptools`, or `build` cannot build local `.whl`/`.tar.gz` distributions without first installing Python build tooling (`python3 -m pip install build setuptools`).
- Media synthesis uses offline pure-Python synthesis (WAV/MIDI/glTF/SVG) and optional host `ffmpeg`; native local LLM execution requires an externally provided `llama-cli` binary + GGUF file or reachable Ollama server.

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
