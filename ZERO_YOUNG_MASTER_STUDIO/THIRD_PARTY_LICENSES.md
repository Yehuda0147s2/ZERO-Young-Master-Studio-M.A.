# Third-Party Licenses & Open-Source Attribution (`THIRD_PARTY_LICENSES.md`)

**ZERO — YOUNG MASTER STUDIO (`v2.0.0`)** uses open-source tools and libraries with **strict separation between software code licenses and external AI model-weight licenses**. No proprietary APIs or paid SDKs are required.

## Core Python Runtime & CLI (Zero Mandatory Third-Party Python Packages)

| Component | Version / Scope | License | Notes |
| --- | --- | --- | --- |
| Python Standard Library | Python >= 3.11 (`sqlite3`, `wave`, `struct`, `json`, `urllib`, `http`, `concurrent.futures`, `unittest`) | PSF License 2.0 | Powers CLI, SQLite WAL persistence, SMF MIDI + WAV synth, glTF 2.0 export, and Ollama REST client |
| SQLite 3 | Bundled via `sqlite3` | Public Domain | Local ACID database |
| Git | System CLI | GPL-2.0 | Version checkpoints & workspace evolution audits |

## Optional Media & Inference Binaries (Invoked via `shell=False` Allowlist)

| Binary / Runtime | Category | Software License | Weight License Separation |
| --- | --- | --- | --- |
| `ffmpeg` | Video (`16:9`, `9:16`, `1:1` MP4 + AAC) | LGPL-2.1+ / GPL-2.0+ (depends on host distribution build) | No AI weights |
| `llama.cpp` (`llama-cli`) | Local GGUF LLM | MIT | User supplies `.gguf` weights; verify model card (Apache-2.0 / MIT / Meta Community License) |
| `ollama` | Local / Remote LLM server | MIT | User pulls weights explicitly; verify each model's weight license |
| `piper` (optional) | Neural TTS | MIT | Per-voice license (CC0 / MIT / research) per `.onnx.json` |
| `whisper.cpp` / `whisper-cli` (optional) | Local STT | MIT | MIT (OpenAI Whisper weights) |
| `fluidsynth` (optional) | MIDI SoundFont synth | LGPL-2.1 | SoundFont license depends on user `.sf2` |
| `blender` (optional) | Desktop 3D CLI | GPL-3.0 | No AI weights |

## Web Studio UI & Bridge Dependencies (`/package.json`)

| Package | License | Role |
| --- | --- | --- |
| `react` / `react-dom` | MIT | Web Studio UI components |
| `three` / `@types/three` | MIT | 3D Virtual HQ, 10 Scene Templates, Architecture Studio Pro WebGL viewport |
| `express` | MIT | Local Node bridge server (`server.ts`) & confined `/api/artifact` media route |
| `lucide-react` | ISC | Monochrome technical UI icons |
| `motion` | MIT | UI motion utilities |
| `tailwindcss` / `@tailwindcss/vite` | MIT | Responsive CSS utility styling |
| `vite` / `@vitejs/plugin-react` | MIT | Frontend build & bundling |
| `typescript` / `tsx` / `esbuild` | Apache-2.0 / MIT | TypeScript compiler & Node test runner |
| `dotenv` | BSD-2-Clause | `.env` configuration loader |

*(Note: `@google/genai` may remain listed in the container template `package.json` but is **not imported or called** anywhere in ZERO's open-source production runtime.)*
