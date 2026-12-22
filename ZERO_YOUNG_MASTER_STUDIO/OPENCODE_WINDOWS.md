# OpenCode on Windows — ZERO Local-First Setup

## Requirements
- Windows 10/11 x64 or ARM64.
- Git.
- Python 3.11+.
- Node.js LTS + npm if installing OpenCode through npm.
- Ollama for local model serving.
- FFmpeg for video rendering. Blender, Whisper.cpp, and ComfyUI are optional adapters.

## Install and verify
From PowerShell, in the repository checkout:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\ZERO_YOUNG_MASTER_STUDIO\scripts\setup-opencode-windows.ps1 -InstallOllama -InstallOpenCode
```

The helper only installs Ollama/OpenCode when the corresponding switches are supplied. It never downloads model weights. If Node.js is missing, install Node.js LTS, reopen PowerShell, and rerun with -InstallOpenCode.

## Local model setup
1. Start Ollama and verify it is available at http://127.0.0.1:11434.
2. Use `ollama list` to inspect models already installed.
3. Select an installed coding model in OpenCode with `/models`. Do not assume a model name before checking the local inventory.
4. Coding agents benefit from a context window of at least 64k tokens, if the machine has enough RAM/VRAM. Configure Ollama's context length deliberately; larger contexts consume more memory.
5. Keep inference local. Do not configure remote providers unless explicitly wanted.

OpenCode's Ollama integration supports local model discovery. The project config intentionally omits a fixed model ID so it does not point at a model that may not exist on this Windows machine.

## Start ZERO with OpenCode
From the repository root:

```powershell
opencode
```

OpenCode reads the project configuration in ZERO_YOUNG_MASTER_STUDIO/.opencode/ and discovers the custom agents and skills. In OpenCode, use the built-in build agent for repository implementation, or select zero-director for production planning.

## ZERO video commands
Run from the repository root:

```powershell
python .\ZERO_YOUNG_MASTER_STUDIO\zero doctor
python .\ZERO_YOUNG_MASTER_STUDIO\zero factory styles
python .\ZERO_YOUNG_MASTER_STUDIO\zero factory remake "C:\Media\source.mp4" --style cinematic
python .\ZERO_YOUNG_MASTER_STUDIO\zero factory remake "C:\Media\source.mp4" --style cyberpunk --output variants\source_cyberpunk.mp4
```

Relative render paths are placed under ZERO_YOUNG_MASTER_STUDIO/output/. Original source media is never overwritten. Outputs are marked PENDING_REVIEW and are not published automatically.

## Notes
- Current style presets are deterministic FFmpeg color/edit treatments, not generative video-to-anime conversion or AI scene regeneration.
- ComfyUI, Blender, Whisper.cpp, OpenCV, RIFE, and Real-ESRGAN remain optional adapters. Install and configure them explicitly; ZERO never downloads large models or weights silently.
- Verify each model's weight license separately from the software's code license.
