"""ZeroProviderRegistry — Unified open-source ecosystem catalog across 9 media & AI categories."""

from __future__ import annotations

import importlib.util
import platform
import shutil
from typing import Any

from core.config import ZeroConfig
from integrations.llm.model_manager import ModelManager
from integrations.providers.manager import ProviderManager
from memory.database import Database, utc_now_iso


class ZeroProviderRegistry:
    """Honest, probe-backed registry covering 9 capability categories with code vs weight license separation."""

    def __init__(
        self,
        *,
        config: ZeroConfig,
        db: Database,
        models: ModelManager,
        providers: ProviderManager,
    ) -> None:
        self.config = config
        self.db = db
        self.models = models
        self.providers = providers

    def catalog(self, *, probe_network: bool = False) -> dict[str, Any]:
        prov_status = self.providers.get_provider_status(probe_network=probe_network)
        llama_runtime = self.models.backend.get_runtime_status()
        local_models = self.models.registry.list_models()
        ffmpeg_path = shutil.which("ffmpeg")
        blender_path = shutil.which("blender")
        piper_path = shutil.which("piper")
        whisper_path = shutil.which("whisper") or shutil.which("whisper-cli")
        fluidsynth_path = shutil.which("fluidsynth")
        ollama_bin = shutil.which("ollama")
        remote_cfg = prov_status["providers"]["ollama_remote"]
        local_cfg = prov_status["providers"]["ollama_local"]
        desktop_only = ["Linux x86_64/ARM64", "macOS", "Windows"]
        all_platforms = ["Linux", "macOS", "Windows", "Android Termux (ARM64)"]
        has_numpy = importlib.util.find_spec("numpy") is not None

        entries: list[dict[str, Any]] = [
            {
                "provider_id": "llm_ollama_remote",
                "category": "llm",
                "provider_name": "Remote Ollama (Private LAN/HTTPS)",
                "runtime_requirements": ["Remote Ollama host (>=0.3.x)", "Reachable LAN/HTTPS endpoint"],
                "supported_platforms": all_platforms,
                "model_availability": (
                    f"remote_url={remote_cfg['base_url']}"
                    if remote_cfg.get("configured")
                    else "Not configured (user must configure endpoint)"
                ),
                "code_license": "MIT (Ollama)",
                "weight_license": "Per-model weight license (e.g. Apache-2.0 Qwen2.5, Meta Llama Community License)",
                "offline_capable": False,
                "network_required": True,
                "resource_requirements": {"client_ram_mb": 64, "host_ram_mb": 4096},
                "compatibility_status": (
                    "READY" if remote_cfg.get("available") else ("CONFIGURED_UNREACHABLE" if remote_cfg.get("configured") else "NOT_CONFIGURED")
                ),
                "notes": "Recommended on Android/Termux to offload heavy LLM inference to desktop/server.",
            },
            {
                "provider_id": "llm_ollama_local",
                "category": "llm",
                "provider_name": "Local Ollama Daemon",
                "runtime_requirements": ["ollama binary on PATH", "Local daemon on 127.0.0.1:11434"],
                "supported_platforms": ["Linux", "macOS", "Windows", "Android Termux (Experimental)"],
                "model_availability": "Local Ollama store (user pulls explicitly)",
                "code_license": "MIT (Ollama)",
                "weight_license": "Per-model open/community weights",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 4096},
                "compatibility_status": (
                    "READY" if local_cfg.get("available") else ("BINARY_ONLY" if ollama_bin else "NOT_INSTALLED")
                ),
                "notes": "Experimental on Android; official binaries target Linux/macOS/Windows.",
            },
            {
                "provider_id": "llm_llama_cpp",
                "category": "llm",
                "provider_name": "llama.cpp (Local GGUF)",
                "runtime_requirements": ["llama-cli binary or llama-cpp-python", "User-supplied .gguf file"],
                "supported_platforms": all_platforms,
                "model_availability": f"{len(local_models)} local GGUF model(s) registered",
                "code_license": "MIT (llama.cpp)",
                "weight_license": "Varies by GGUF base model (Apache-2.0 / MIT / Meta Community)",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 1024, "single_model_mode": self.config.single_model_mode},
                "compatibility_status": "READY" if (llama_runtime.get("available") and local_models) else ("RUNTIME_NO_MODEL" if llama_runtime.get("available") else "NOT_INSTALLED"),
                "notes": "Never downloads GGUF weights automatically.",
            },
            {
                "provider_id": "tts_piper_and_studio_cue",
                "category": "tts",
                "provider_name": "Piper Neural TTS / Studio Vocal Cue Synthesizer",
                "runtime_requirements": ["Optional piper ONNX binary + .onnx voice model; built-in cue synth always offline"],
                "supported_platforms": all_platforms,
                "model_availability": "Piper binary found" if piper_path else "Built-in PCM vocal timing bed (no Piper ONNX voice installed)",
                "code_license": "MIT (Piper / ZERO stdlib)",
                "weight_license": "Per-voice CC0/MIT/Research terms in Piper voice card",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 256},
                "compatibility_status": "READY" if piper_path else "BUILTIN_CUE_FALLBACK",
                "notes": "Honest distinction: full speech synthesis requires Piper voice packs; timing WAV cue bed works purely offline.",
            },
            {
                "provider_id": "stt_whisper_cpp",
                "category": "stt",
                "provider_name": "whisper.cpp / Faster-Whisper",
                "runtime_requirements": ["whisper-cli / whisper executable + GGML/CT2 model"],
                "supported_platforms": all_platforms,
                "model_availability": "whisper binary detected" if whisper_path else "No local STT model installed",
                "code_license": "MIT (whisper.cpp)",
                "weight_license": "MIT (OpenAI Whisper weights)",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 768},
                "compatibility_status": "READY" if whisper_path else "NOT_INSTALLED",
                "notes": "Subtitle timing falls back deterministically to script timing when STT binary is absent.",
            },
            {
                "provider_id": "music_studio_midi_wav",
                "category": "music",
                "provider_name": "ZERO Modular SMF MIDI + Pure-Python Synth (Optional FluidSynth)",
                "runtime_requirements": ["Python 3.11+ stdlib (built-in)", "Optional fluidsynth + SoundFont"],
                "supported_platforms": all_platforms,
                "model_availability": "Built-in SMF + polyphonic PCM synth active" + (" + FluidSynth detected" if fluidsynth_path else ""),
                "code_license": "MIT (ZERO 2.0) / LGPL-2.1 (FluidSynth optional)",
                "weight_license": "Zero external weights required (procedural synthesis)",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 64},
                "compatibility_status": "READY",
                "notes": "Generates valid SMF Type-1 .mid and stem-separated .wav completely offline.",
            },
            {
                "provider_id": "image_svg_and_comfy",
                "category": "image",
                "provider_name": "ZERO Parametric SVG / Procedural Textures (+ Optional Stable Diffusion/ComfyUI)",
                "runtime_requirements": ["Built-in SVG & Canvas renderer", "Optional local ComfyUI/SD host for raster diffusion"],
                "supported_platforms": ["All platforms (SVG)", "Desktop GPU (optional diffusion)"],
                "model_availability": "Built-in vector SVG & procedural diagram engine ready",
                "code_license": "MIT (ZERO) / GPL-3.0 (ComfyUI optional)",
                "weight_license": "CreativeML Open RAIL / Apache-2.0 depending on user model",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 48},
                "compatibility_status": "READY",
                "notes": "Raster diffusion models are NOT bundled or auto-downloaded; diagrams/thumbnails render offline.",
            },
            {
                "provider_id": "video_ffmpeg",
                "category": "video",
                "provider_name": "FFmpeg H.264/AAC Assembler",
                "runtime_requirements": ["ffmpeg with libx264 & aac codecs"],
                "supported_platforms": all_platforms,
                "model_availability": ffmpeg_path or "ffmpeg not on PATH",
                "code_license": "LGPL-2.1+ / GPL-2.0+ (system ffmpeg build)",
                "weight_license": "N/A (deterministic codec pipeline)",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 256},
                "compatibility_status": "READY" if ffmpeg_path else "NOT_INSTALLED",
                "notes": "Renders 16:9 master MP4 and 9:16 / 1:1 Shorts variations offline.",
            },
            {
                "provider_id": "3d_gltf_threejs_blender",
                "category": "3d",
                "provider_name": "ZERO Pure-Python glTF 2.0 + Three.js WebGL (+ Optional Blender)",
                "runtime_requirements": ["Python stdlib glTF builder + Three.js (MIT)", "Optional Blender >=3.6"],
                "supported_platforms": [*all_platforms, *desktop_only],
                "model_availability": f"glTF 2.0 builder + Three.js READY | Blender={'installed' if blender_path else 'not installed'}",
                "code_license": "MIT (ZERO & Three.js) / GPL-3.0 (Blender CLI optional)",
                "weight_license": "N/A (procedural parametric geometry)",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 128},
                "compatibility_status": "READY",
                "notes": "10 scene templates & Architecture Studio Pro glTF work without Blender.",
            },
            {
                "provider_id": "animation_character_controller",
                "category": "animation",
                "provider_name": "Young Master 2.0 Keyframe & Three.js Mixer Controller",
                "runtime_requirements": ["Validated rig clip list + deterministic timeline"],
                "supported_platforms": all_platforms,
                "model_availability": "5 canonical clips + rule-based gaze/gesture controller READY",
                "code_license": "MIT (ZERO 2.0)",
                "weight_license": "N/A (deterministic kinematics)",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 32},
                "compatibility_status": "READY",
                "notes": "Strict clip verification rejects unknown rig clips with explicit fallback.",
            },
            {
                "provider_id": "research_local_memory_and_web",
                "category": "research",
                "provider_name": "ZERO Factual Citation Indexer & Project Memory",
                "runtime_requirements": ["SQLite FTS/memory store (always offline)", "Optional local LLM synthesis"],
                "supported_platforms": all_platforms,
                "model_availability": f"SQLite offline research store active (numpy={has_numpy})",
                "code_license": "MIT (ZERO 2.0)",
                "weight_license": "N/A (user project citations & memory)",
                "offline_capable": True,
                "network_required": False,
                "resource_requirements": {"min_ram_mb": 32},
                "compatibility_status": "READY",
                "notes": "Separates cited facts from generated educational commentary.",
            },
        ]

        now = utc_now_iso()
        with self.db.connect() as conn:
            for e in entries:
                conn.execute(
                    """
                    INSERT INTO provider_ecosystem (
                        provider_id, category, provider_name, runtime_requirements_json,
                        supported_platforms_json, model_availability, code_license, weight_license,
                        offline_capable, network_required, resource_requirements_json,
                        compatibility_status, probed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(provider_id) DO UPDATE SET
                        runtime_requirements_json = excluded.runtime_requirements_json,
                        model_availability = excluded.model_availability,
                        compatibility_status = excluded.compatibility_status,
                        probed_at = excluded.probed_at
                    """,
                    (
                        e["provider_id"],
                        e["category"],
                        e["provider_name"],
                        self.db.dumps(e["runtime_requirements"]),
                        self.db.dumps(e["supported_platforms"]),
                        e["model_availability"],
                        e["code_license"],
                        e["weight_license"],
                        1 if e["offline_capable"] else 0,
                        1 if e["network_required"] else 0,
                        self.db.dumps(e["resource_requirements"]),
                        e["compatibility_status"],
                        now,
                    ),
                )

        categories = sorted({e["category"] for e in entries})
        return {
            "host_architecture": platform.machine(),
            "device_profile": self.config.device_profile,
            "categories_covered": categories,
            "category_count": len(categories),
            "provider_count": len(entries),
            "ready_count": sum(1 for e in entries if e["compatibility_status"] == "READY"),
            "providers": entries,
            "probed_at": now,
        }
