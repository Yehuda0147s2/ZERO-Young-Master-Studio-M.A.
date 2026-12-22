---
name: video-remake
description: Plan and create a new edit from user-provided video while preserving source assets.
---

# Video remake workflow

1. Inspect the source file, duration, frame size, frame rate, audio streams, and available disk space.
2. Establish a creative brief: target platform, aspect ratio, pacing, style, captions, language, and output format.
3. Create a timeline/edit decision list before rendering.
4. Select deterministic FFmpeg transformations for color, crop, scale, audio normalization, and subtitles.
5. Use optional local AI adapters only when explicitly installed and configured (for example ComfyUI for image/video workflows, Whisper for transcription, Blender for 3D).
6. Preserve the original source; write versioned outputs and a manifest.
7. Verify output with a fresh probe and mark it PENDING_REVIEW. Never publish automatically.

A color preset is not generative style transfer. State clearly when a requested look requires a compatible local model/workflow that is not installed.
