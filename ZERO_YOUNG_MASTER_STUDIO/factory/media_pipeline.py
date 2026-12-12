"""Pure-Python media synthesis and offline FFmpeg video assembly for Phase 5 Factory."""

from __future__ import annotations

import math
import shutil
import struct
import wave
from pathlib import Path
from typing import Any

from core.permissions import run_allowlisted_command


def generate_studio_wav(
    target_path: Path,
    duration_seconds: float = 6.0,
    sample_rate: int = 22050,
    seed_text: str = "ZERO",
) -> dict[str, Any]:
    """Synthesize a clean multi-cue studio narration chime + bed WAV file using Python stdlib."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    total_frames = max(sample_rate, int(duration_seconds * sample_rate))

    # Derive subtle melodic root pitch deterministically from project seed_text
    scale_hz = [261.63, 293.66, 329.63, 392.00, 440.00]
    root_idx = sum(ord(ch) for ch in seed_text) % len(scale_hz)
    f0 = scale_hz[root_idx]
    f1 = f0 * 1.25
    f2 = f0 * 1.5

    pcm_frames = bytearray()
    for i in range(total_frames):
        t = i / sample_rate
        # Smooth attack/decay envelope + cue pulse every 2 seconds
        cue_t = t % 2.0
        pulse = math.exp(-3.2 * cue_t)
        global_env = min(1.0, t / 0.12) * min(1.0, max(0.0, (duration_seconds - t) / 0.25))
        tone = (
            0.48 * math.sin(2.0 * math.pi * f0 * t)
            + 0.28 * math.sin(2.0 * math.pi * f1 * t)
            + 0.18 * math.sin(2.0 * math.pi * f2 * t)
        )
        sample = max(-0.95, min(0.95, tone * (0.28 + 0.55 * pulse) * global_env))
        pcm_frames.extend(struct.pack("<h", int(sample * 32767)))

    with wave.open(str(target_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(bytes(pcm_frames))

    return {
        "ok": True,
        "sample_rate": sample_rate,
        "channels": 1,
        "duration_seconds": round(total_frames / sample_rate, 2),
        "bytes": target_path.stat().st_size,
    }


def _escape_drawtext(text: str) -> str:
    cleaned = "".join(ch if (ch.isalnum() or ch in " -_.,:()") else " " for ch in text)
    cleaned = " ".join(cleaned.split())[:72] or "ZERO YOUNG MASTER STUDIO"
    return cleaned.replace(":", "\\:").replace("'", "\\'")


def assemble_studio_video(
    *,
    output_mp4_path: Path,
    audio_wav_path: Path | None,
    subtitles_srt_path: Path | None,
    title: str,
    objective: str,
    cwd: Path,
    duration_seconds: int = 6,
) -> dict[str, Any]:
    """Assemble an open-source 1280x720 MP4 video using FFmpeg when installed."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return {
            "rendered": False,
            "reason": "ffmpeg_missing",
            "detail": "FFmpeg executable not found on PATH; edit manifest created without MP4 render.",
        }

    output_mp4_path.parent.mkdir(parents=True, exist_ok=True)
    safe_title = _escape_drawtext(title)
    safe_obj = _escape_drawtext(objective)

    # Render rich studio slate + animated accent sweep + audio bed via FFmpeg filtergraph
    vf = (
        f"drawbox=x=56:y=56:w=1168:h=608:color=#1E293B@0.92:t=fill,"
        f"drawbox=x=56:y=56:w=1168:h=6:color=#D4A017@1.0:t=fill,"
        f"drawtext=text='ZERO - YOUNG MASTER STUDIO':x=96:y=118:fontsize=26:fontcolor=#D4A017,"
        f"drawtext=text='{safe_title}':x=96:y=220:fontsize=46:fontcolor=#F8FAFC,"
        f"drawtext=text='{safe_obj}':x=96:y=305:fontsize=26:fontcolor=#CBD5E1,"
        f"drawtext=text='Phase 4+5 Autonomous Production Output (1280x720 H.264)':x=96:y=585:fontsize=20:fontcolor=#94A3B8"
    )
    if subtitles_srt_path and subtitles_srt_path.is_file():
        # Escape path for ffmpeg subtitles filter cleanly
        srt_escaped = str(subtitles_srt_path.resolve()).replace("\\", "/").replace(":", "\\:")
        vf += f",subtitles='{srt_escaped}':force_style='FontSize=22,PrimaryColour=&H00F8FAFC&'"

    cmd = [
        ffmpeg_bin,
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=#0F172A:s=1280x720:r=24:d={max(2, duration_seconds)}",
    ]
    has_audio = bool(audio_wav_path and audio_wav_path.is_file())
    if has_audio:
        cmd.extend(["-i", str(audio_wav_path)])
    cmd.extend(["-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"])
    if has_audio:
        cmd.extend(["-c:a", "aac", "-shortest"])
    else:
        cmd.append("-an")
    cmd.append(str(output_mp4_path))

    res = run_allowlisted_command(cmd, cwd=cwd, timeout_seconds=45)
    if res.returncode != 0 or not output_mp4_path.is_file() or output_mp4_path.stat().st_size == 0:
        # Retry once without subtitles filter if libass/fonts failed on constrained system
        fallback_cmd = [
            ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=#0F172A:s=1280x720:r=24:d={max(2, duration_seconds)}",
        ]
        if has_audio:
            fallback_cmd.extend(["-i", str(audio_wav_path)])
        fallback_cmd.extend(
            [
                "-vf",
                "drawbox=x=56:y=56:w=1168:h=608:color=#1E293B:t=fill,drawbox=x=56:y=56:w=1168:h=8:color=#D4A017:t=fill",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
            ]
        )
        if has_audio:
            fallback_cmd.extend(["-c:a", "aac", "-shortest"])
        else:
            fallback_cmd.append("-an")
        fallback_cmd.append(str(output_mp4_path))
        res = run_allowlisted_command(fallback_cmd, cwd=cwd, timeout_seconds=45)

    if res.returncode != 0 or not output_mp4_path.is_file() or output_mp4_path.stat().st_size == 0:
        return {
            "rendered": False,
            "reason": "ffmpeg_error",
            "detail": (res.stderr or res.stdout or "FFmpeg failed").strip()[:400],
        }

    return {
        "rendered": True,
        "codec_video": "h264",
        "codec_audio": "aac" if has_audio else "none",
        "resolution": "1280x720",
        "bytes": output_mp4_path.stat().st_size,
    }
