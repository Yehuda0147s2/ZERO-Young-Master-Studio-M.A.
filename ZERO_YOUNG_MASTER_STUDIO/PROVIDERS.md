# ZERO 2.0 Open-Source Provider Ecosystem (`PROVIDERS.md`)

**Policy:** Open-source-first, honest runtime & hardware capability reporting, **zero automatic weight downloads**, and **strict separation between software/code licenses and model-weight licenses**.

Inspect the live catalog anytime via CLI or the Web Studio (`Providers & QA` tab):

```bash
./zero providers catalog
./zero --json providers catalog --probe
```

---

## 9 Capability Categories

| Category | Provider ID | Runtime / Requirements | Platforms | Code License | Weight License Boundary |
| --- | --- | --- | --- | --- | --- |
| `llm` | `llm_ollama_remote` | Remote Ollama >= 0.3.x over LAN/Tailscale/HTTPS | Linux, macOS, Windows, Android Termux | MIT (Ollama) | Per-model weight license (Apache-2.0, MIT, Llama Community License, etc.) |
| `llm` | `llm_ollama_local` | Local `ollama` daemon (`127.0.0.1:11434`) | Linux, macOS, Windows, Termux (Experimental) | MIT (Ollama) | Per-model open/community weight license |
| `llm` | `llm_llama_cpp` | `llama-cli` binary or `llama-cpp-python` + local `.gguf` | Linux, macOS, Windows, Android Termux | MIT (`llama.cpp`) | Varies by `.gguf` base model |
| `tts` | `tts_piper_and_studio_cue` | Optional `piper` binary + `.onnx` voice; built-in PCM cue synth works offline | Linux, macOS, Windows, Android Termux | MIT (Piper / ZERO stdlib) | Per-voice license in Piper voice card |
| `stt` | `stt_whisper_cpp` | Optional `whisper` / `whisper-cli` + GGML/CT2 weights; deterministic script fallback when absent | Linux, macOS, Windows, Android Termux | MIT (`whisper.cpp`) | MIT (Whisper weights) |
| `music` | `music_studio_midi_wav` | Python 3.11+ stdlib SMF Type-1 MIDI + polyphonic PCM synth (+ optional FluidSynth) | All platforms | MIT (ZERO 2.0) / LGPL-2.1 (FluidSynth optional) | Zero external weights required |
| `image` | `image_svg_and_comfy` | Built-in SVG diagram/thumbnail renderer (+ optional ComfyUI/SD raster diffusion) | All (SVG) / Desktop GPU (Diffusion) | MIT (ZERO) / GPL-3.0 (ComfyUI optional) | CreativeML Open RAIL / Apache-2.0 (user-supplied weights) |
| `video` | `video_ffmpeg` | System `ffmpeg` (`libx264`, `aac`) | All platforms | LGPL-2.1+ / GPL-2.0+ (system `ffmpeg`) | N/A (deterministic encoder) |
| `3d` | `3d_gltf_threejs_blender` | Pure-Python glTF 2.0 + Three.js WebGL (+ optional Blender >= 3.6) | All platforms (Three.js/glTF); Desktop (Blender) | MIT (ZERO & Three.js) / GPL-3.0 (Blender optional) | N/A (parametric procedural geometry) |
| `animation` | `animation_character_controller` | Validated rig clip controller (`CharacterIntelligenceController`) | All platforms | MIT (ZERO 2.0) | N/A (deterministic kinematics) |
| `research` | `research_local_memory_and_web` | SQLite local memory & citation store | All platforms | MIT (ZERO 2.0) | N/A (user project citations & memory) |

---

## Capability Status Meanings

- `READY` — Verified on the host right now (`ffmpeg`, `glTF`, `music`, `svg`, `research`, or reachable Ollama / registered GGUF).
- `BUILTIN_CUE_FALLBACK` — Built-in PCM vocal timing cue works offline; full neural speech synthesis awaits user-installed `piper` + `.onnx` voice.
- `NOT_INSTALLED` / `NOT_CONFIGURED` / `RUNTIME_NO_MODEL` — Tool or weights are absent or unconfigured; ZERO never fabricates capabilities or downloads weights silently.
