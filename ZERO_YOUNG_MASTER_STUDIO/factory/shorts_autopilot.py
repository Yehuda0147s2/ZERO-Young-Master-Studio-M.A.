"""Shorts Autopilot 2.0 — Platform-ready 9:16 & 1:1 vertical variations with review gate & scene caching."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from core.permissions import run_allowlisted_command


SHORT_PLATFORM_SPECS: tuple[dict[str, Any], ...] = (
    {
        "platform": "YouTube Shorts",
        "slug": "youtube_shorts",
        "aspect_ratio": "9:16",
        "width": 720,
        "height": 1280,
        "max_duration_sec": 58,
        "safe_area": {"top_px": 140, "bottom_px": 260, "left_px": 48, "right_px": 110},
        "hashtag_limit": 5,
    },
    {
        "platform": "Instagram Reels",
        "slug": "instagram_reels",
        "aspect_ratio": "9:16",
        "width": 720,
        "height": 1280,
        "max_duration_sec": 60,
        "safe_area": {"top_px": 160, "bottom_px": 290, "left_px": 48, "right_px": 120},
        "hashtag_limit": 8,
    },
    {
        "platform": "TikTok",
        "slug": "tiktok",
        "aspect_ratio": "9:16",
        "width": 720,
        "height": 1280,
        "max_duration_sec": 60,
        "safe_area": {"top_px": 150, "bottom_px": 310, "left_px": 48, "right_px": 130},
        "hashtag_limit": 6,
    },
    {
        "platform": "Facebook Reels",
        "slug": "facebook_reels",
        "aspect_ratio": "9:16",
        "width": 720,
        "height": 1280,
        "max_duration_sec": 60,
        "safe_area": {"top_px": 150, "bottom_px": 270, "left_px": 48, "right_px": 110},
        "hashtag_limit": 5,
    },
)


def _safe_ffmpeg_text(text: str, limit: int = 58) -> str:
    clean = "".join(ch if (ch.isalnum() or ch in " -_.,!()") else " " for ch in text)
    clean = " ".join(clean.split())[:limit] or "ZERO YOUNG MASTER"
    return clean.replace(":", "\\:").replace("'", "\\'")


def _write_vertical_thumbnail_svg(
    target_svg: Path,
    *,
    platform: str,
    hook: str,
    title: str,
    accent: str = "#F59E0B",
) -> None:
    escaped_hook = hook.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    escaped_title = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="1280" viewBox="0 0 720 1280">\n'
        '  <defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#0F172A"/><stop offset="100%" stop-color="#1E293B"/>'
        "</linearGradient></defs>\n"
        '  <rect width="720" height="1280" fill="url(#bg)"/>\n'
        f'  <rect x="48" y="160" width="624" height="6" fill="{accent}"/>\n'
        f'  <text x="48" y="220" fill="{accent}" font-family="sans-serif" font-size="24" font-weight="700">{platform}</text>\n'
        f'  <text x="48" y="310" fill="#F8FAFC" font-family="sans-serif" font-size="40" font-weight="700">{escaped_title[:32]}</text>\n'
        f'  <text x="48" y="400" fill="#CBD5E1" font-family="sans-serif" font-size="28">{escaped_hook[:42]}</text>\n'
        '  <rect x="48" y="880" width="624" height="110" rx="10" fill="#0B1222" stroke="#334155"/>\n'
        '  <text x="72" y="946" fill="#E2E8F0" font-family="sans-serif" font-size="24">Young Master Studio · Pending Review</text>\n'
        "</svg>\n"
    )
    target_svg.parent.mkdir(parents=True, exist_ok=True)
    target_svg.write_text(svg, encoding="utf-8")


class ShortsAutopilot:
    """Builds multi-platform vertical Shorts/Reels from a master project timeline with scene reuse."""

    def generate_shorts_pack(
        self,
        *,
        root_dir: Path,
        outputs_dir: Path,
        project_id: str,
        title: str,
        objective: str,
        scenes: list[dict[str, Any]],
        soundtrack_wav: Path | None,
        platforms: list[str] | None = None,
        aspect_override: str | None = None,
        count: int = 4,
    ) -> dict[str, Any]:
        shorts_dir = outputs_dir / "shorts"
        shorts_dir.mkdir(parents=True, exist_ok=True)
        cache_path = shorts_dir / "shorts_scene_cache.json"
        prev_cache: dict[str, str] = {}
        if cache_path.is_file():
            try:
                prev_cache = json.loads(cache_path.read_text(encoding="utf-8"))
            except Exception:
                prev_cache = {}

        requested_platforms = set(platforms) if platforms else None
        selected_specs = [
            spec
            for spec in SHORT_PLATFORM_SPECS
            if requested_platforms is None or spec["platform"] in requested_platforms or spec["slug"] in requested_platforms
        ][: max(1, min(4, count))]

        hook_templates = [
            f"3 insights from {title[:32]} you can apply immediately",
            f"Why {title[:32]} changes how modern teams build",
            f"The visual breakdown of {title[:32]} in 30 seconds",
            f"Master {title[:32]} step-by-step with Young Master",
        ]

        ffmpeg_bin = shutil.which("ffmpeg")
        variations: list[dict[str, Any]] = []
        new_cache: dict[str, str] = {}

        for idx, spec in enumerate(selected_specs):
            slug = str(spec["slug"])
            aspect = aspect_override or str(spec["aspect_ratio"])
            width, height = (720, 720) if aspect == "1:1" else (int(spec["width"]), int(spec["height"]))
            picked_scenes = scenes[idx : idx + 2] if scenes[idx : idx + 2] else scenes[:2]
            hook = hook_templates[idx % len(hook_templates)]
            short_script = (
                f"HOOK: {hook}. "
                + " ".join(str(s.get("narration", s.get("title", ""))) for s in picked_scenes)[:260]
                + " SAVE FOR REVIEW."
            )

            sig_payload = json.dumps(
                {
                    "title": title,
                    "aspect": aspect,
                    "hook": hook,
                    "scenes": [s.get("scene_id") for s in picked_scenes],
                    "script": short_script,
                },
                sort_keys=True,
            )
            scene_hash = hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:16]
            new_cache[slug] = scene_hash

            thumb_svg = shorts_dir / f"{slug}_thumb.svg"
            _write_vertical_thumbnail_svg(thumb_svg, platform=str(spec["platform"]), hook=hook, title=title)

            mp4_path = shorts_dir / f"{slug}_{aspect.replace(':', 'x')}.mp4"
            reused_existing = (
                prev_cache.get(slug) == scene_hash
                and mp4_path.is_file()
                and mp4_path.stat().st_size > 0
            )
            render_status: dict[str, Any]
            if reused_existing:
                render_status = {"rendered": True, "reused_cached_render": True, "bytes": mp4_path.stat().st_size}
            elif ffmpeg_bin:
                vf = (
                    f"drawbox=x=36:y=110:w={width - 72}:h={height - 240}:color=#1E293B@0.92:t=fill,"
                    f"drawbox=x=36:y=110:w={width - 72}:h=8:color=#F59E0B@1.0:t=fill,"
                    f"drawtext=text='{_safe_ffmpeg_text(str(spec['platform']))}':x=64:y=185:fontsize=26:fontcolor=#F59E0B,"
                    f"drawtext=text='{_safe_ffmpeg_text(title, 30)}':x=64:y=260:fontsize=38:fontcolor=#F8FAFC,"
                    f"drawtext=text='{_safe_ffmpeg_text(hook, 42)}':x=64:y=350:fontsize=24:fontcolor=#CBD5E1,"
                    f"drawtext=text='Young Master Short {aspect}':x=64:y={height - 190}:fontsize=22:fontcolor=#94A3B8"
                )
                cmd = [
                    ffmpeg_bin,
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=c=#091122:s={width}x{height}:r=24:d=4",
                ]
                has_audio = bool(soundtrack_wav and soundtrack_wav.is_file())
                if has_audio:
                    cmd.extend(["-i", str(soundtrack_wav)])
                cmd.extend(["-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-t", "4"])
                if has_audio:
                    cmd.extend(["-c:a", "aac", "-shortest"])
                else:
                    cmd.append("-an")
                cmd.append(str(mp4_path))

                proc = run_allowlisted_command(cmd, cwd=root_dir, timeout_seconds=45)
                if proc.returncode == 0 and mp4_path.is_file() and mp4_path.stat().st_size > 0:
                    render_status = {
                        "rendered": True,
                        "reused_cached_render": False,
                        "resolution": f"{width}x{height}",
                        "bytes": mp4_path.stat().st_size,
                    }
                else:
                    render_status = {"rendered": False, "reason": "ffmpeg_error", "detail": proc.stderr[:240]}
            else:
                render_status = {"rendered": False, "reason": "ffmpeg_missing"}

            rel_video = str(mp4_path.relative_to(root_dir)) if mp4_path.is_file() else None
            rel_thumb = str(thumb_svg.relative_to(root_dir))
            variations.append(
                {
                    "short_id": f"SHRT-{slug.upper()}",
                    "platform": spec["platform"],
                    "slug": slug,
                    "aspect_ratio": aspect,
                    "resolution": f"{width}x{height}",
                    "hook": hook,
                    "shortened_script": short_script,
                    "selected_scenes": [s.get("scene_id") for s in picked_scenes],
                    "caption_safe_area": spec["safe_area"],
                    "title": f"{title} — {spec['platform']} Edition",
                    "description": f"{objective}\n\nPresented by Young Master · Generated offline by ZERO 2.0.",
                    "hashtags": ["#YoungMasterStudio", "#OpenSourceAI", "#Education"][: int(spec["hashtag_limit"])],
                    "thumbnail_path": rel_thumb,
                    "video_path": rel_video,
                    "music_cue": str(soundtrack_wav.relative_to(root_dir)) if soundtrack_wav and soundtrack_wav.is_file() else None,
                    "scene_hash": scene_hash,
                    "render_status": render_status,
                    "approval_status": "PENDING_REVIEW",
                    "public_publish_authorized": False,
                }
            )

        cache_path.write_text(json.dumps(new_cache, indent=2) + "\n", encoding="utf-8")
        manifest_path = shorts_dir / "shorts_autopilot_manifest.json"
        manifest = {
            "project_id": project_id,
            "variation_count": len(variations),
            "human_review_required": True,
            "public_publish_authorized": False,
            "variations": variations,
        }
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        manifest["manifest_path"] = str(manifest_path.relative_to(root_dir))
        return manifest
