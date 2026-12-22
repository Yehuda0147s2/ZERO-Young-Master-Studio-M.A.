# ZERO Video Studio Architecture

## Goals
A local-first, renderer-agnostic production layer for creating new edits and style variants from user-owned or licensed media. OpenCode is the coding/orchestration interface; ZERO owns production state, assets, manifests, and quality gates.

## Current implementation
- factory/video_studio.py: deterministic FFmpeg style variants and style catalog.
- factory/shorts_autopilot.py: existing vertical social variants.
- factory/media_pipeline.py: existing audio/video assembly.
- director/: existing production director and checkpoints.
- integrations/providers/: existing local Ollama and llama.cpp provider infrastructure.

The first renderer supports cinematic, noir, cyberpunk, vintage, documentary, music-video, and anime-inspired color/edit looks. These are deterministic post-processing looks, not generative scene replacement or true animation conversion.

## Target adapters
- FFmpeg: transcode, trim, crop, scale, color, audio, captions, muxing.
- Whisper.cpp: local speech transcription and subtitle timing.
- ComfyUI: optional user-configured local image/video diffusion workflows.
- Blender: optional procedural 3D, compositing, and animation.
- OpenCV: optional shot detection, stabilization, tracking, and frame analysis.
- RIFE / Real-ESRGAN: optional frame interpolation and enhancement, subject to model license and hardware checks.

Adapters must be capability-probed, optional, and independently testable. Do not auto-download binaries, checkpoints, or model weights. Record code license and model/weight license separately.

## Timeline contract
A production manifest should record schema version, project ID, source asset path and checksum, output variants, target dimensions/fps, ordered shots, time ranges, transitions, filter profile, subtitle/audio assets, tool versions, and quality status. Preserve provenance and never overwrite source media.

## Windows local model setup
OpenCode uses Ollama at http://127.0.0.1:11434 when running locally. Start with Ollama model discovery, then select an installed model in OpenCode. Coding-agent models need a large context window (64k recommended by Ollama's OpenCode integration). Choose model size based on available RAM/VRAM; ZERO does not pull weights automatically. The repository OpenCode config deliberately does not hard-code a model that may not exist on the user's PC.

## Safety and publishing
Use only media the user owns or has permission to transform. Keep public publishing disabled until a human explicitly approves the final output.
