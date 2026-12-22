"""Local-first deterministic video style variants for ZERO Video Studio.

These presets perform FFmpeg post-processing; they are not generative video models.
Optional generative adapters are deliberately kept separate from this core module.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from core.permissions import run_allowlisted_command


STYLE_PROFILES: dict[str, dict[str, str]] = {
    "cinematic": {"description": "Wide cinematic contrast, restrained saturation, and vignette.", "filters": "eq=contrast=1.12:saturation=0.88:gamma=0.98,vignette=PI/5"},
    "noir": {"description": "Monochrome high-contrast noir look.", "filters": "hue=s=0,eq=contrast=1.28:brightness=-0.02,vignette=PI/4"},
    "cyberpunk": {"description": "High-saturation neon-leaning color treatment.", "filters": "eq=contrast=1.18:saturation=1.42:gamma=0.96,colorbalance=rs=0.08:bs=0.12"},
    "vintage": {"description": "Warm faded film-inspired color treatment.", "filters": "colorchannelmixer=.393:.769:.189:.349:.686:.168:.272:.534:.131,eq=contrast=0.92:brightness=0.025"},
    "documentary": {"description": "Natural, restrained contrast and subtle sharpening.", "filters": "eq=contrast=1.04:saturation=0.96,unsharp=5:5:0.45:5:5:0.0"},
    "music-video": {"description": "Punchy contrast and saturated color.", "filters": "eq=contrast=1.22:saturation=1.28:gamma=0.97,unsharp=5:5:0.6"},
    "anime-inspired": {"description": "Graphic, crisp color treatment; not a true anime conversion.", "filters": "eq=contrast=1.2:saturation=1.18,unsharp=7:7:0.9:7:7:0.0"},
}


def list_style_profiles() -> list[dict[str, str]]:
    """Return stable style identifiers and descriptions."""
    return [{"style": key, **value} for key, value in STYLE_PROFILES.items()]


def render_style_variant(
    *,
    source_path: Path,
    output_path: Path,
    style: str,
    cwd: Path,
    crf: int = 20,
) -> dict[str, Any]:
    """Render a new MP4 style variant; never modifies the source file."""
    profile = STYLE_PROFILES.get(style)
    if profile is None:
        raise ValueError(f"Unknown style {style!r}. Available: {', '.join(STYLE_PROFILES)}")
    source = source_path.expanduser().resolve(strict=True)
    if not source.is_file():
        raise ValueError("Source media must be a regular file.")
    root = cwd.resolve()
    output_root = (root / "output").resolve()
    output = output_path.expanduser()
    if not output.is_absolute():
        output = output_root / output
    output = output.resolve()
    if output == source:
        raise ValueError("Output path must not overwrite the source media.")
    if not output.is_relative_to(output_root):
        raise ValueError("Output must remain inside ZERO's output directory.")
    if output.suffix.lower() != ".mp4":
        raise ValueError("Output file must use the .mp4 extension.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"rendered": False, "reason": "ffmpeg_missing", "style": style}
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg, "-y", "-i", str(source), "-map", "0:v:0", "-map", "0:a?", "-vf",
        profile["filters"], "-c:v", "libx264", "-preset", "medium", "-crf",
        str(max(16, min(28, int(crf)))), "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-b:a", "192k", "-movflags", "+faststart", str(output),
    ]
    result = run_allowlisted_command(command, cwd=root, timeout_seconds=900)
    if result.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
        return {"rendered": False, "reason": "ffmpeg_error", "detail": (result.stderr or result.stdout or "FFmpeg failed").strip()[:500], "style": style}
    manifest = {
        "schema_version": "1.0",
        "operation": "deterministic_style_variant",
        "source": str(source),
        "output": str(output),
        "style": style,
        "description": profile["description"],
        "renderer": "FFmpeg",
        "approval_status": "PENDING_REVIEW",
        "public_publish_authorized": False,
    }
    manifest_path = output.with_suffix(".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {
        "rendered": True, "style": style, "output": str(output),
        "manifest": str(manifest_path), "bytes": output.stat().st_size,
        "approval_status": "PENDING_REVIEW", "public_publish_authorized": False,
    }
