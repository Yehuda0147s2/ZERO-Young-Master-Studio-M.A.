# TESTING.md — Automated & Browser Verification Commands

All tests execute offline against real modules, SQLite databases, real FFmpeg/WAV/MIDI/glTF generators, and real local Chromium rendering.

## 1. Python Backend Suites (`unittest`)
Run from workspace root (`/app/applet`):
```bash
python3 -m unittest discover -s ZERO_YOUNG_MASTER_STUDIO/tests -t ZERO_YOUNG_MASTER_STUDIO -v
```
Or directly inside `ZERO_YOUNG_MASTER_STUDIO/`:
```bash
./zero evolution test
```
Suites cover:
- `tests/unit/test_core_foundation.py`
- `tests/unit/test_phase3_intelligence.py`
- `tests/unit/test_v030_dual_ollama.py`
- `tests/unit/test_v040_world_and_factory.py`
- `tests/unit/test_v200_ecosystem_modules.py`
- `tests/integration/test_zero_echo_pipeline.py`
- `tests/integration/test_phase3_collaboration.py`
- `tests/integration/test_v030_ollama_agents_echo.py`
- `tests/integration/test_v040_full_studio.py`
- `tests/integration/test_v200_end_to_end.py`
- `tests/system/test_cli_end_to_end.py`

New video studio unit suite: `tests/unit/test_video_studio.py` (included by unittest discovery).

## 2. TypeScript Pure Logic & CLI Parser Suites (`node --test`)
```bash
npx --yes tsx --test src/lib/*.test.ts
```

## 3. Build, Lint, & Typecheck
```bash
npm run lint
npm run build
```

## 4. CLI End-to-End Smoke Verification
```bash
python3 ZERO_YOUNG_MASTER_STUDIO/cli/main.py --json doctor
python3 ZERO_YOUNG_MASTER_STUDIO/cli/main.py --json agents workforce
python3 ZERO_YOUNG_MASTER_STUDIO/cli/main.py --json providers catalog
python3 ZERO_YOUNG_MASTER_STUDIO/cli/main.py --json director run "Educational AI lesson with Young Master and 3 Shorts"
```
