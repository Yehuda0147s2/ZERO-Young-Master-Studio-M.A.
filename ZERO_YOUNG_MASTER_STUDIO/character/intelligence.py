"""Young Master Digital Human 2.0 — Personality consistency, 5 presentation styles, and validated animation controller."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from world.studio_scene import YOUNG_MASTER_CHARACTER_SPEC

# Exact canonical clips supported by both the glTF rig and Three.js Studio viewport
DEFAULT_LOADED_RIG_CLIPS: tuple[str, ...] = (
    "idle_stance",
    "intro_wave_welcome",
    "diagram_gaze_point",
    "key_fact_emphasis",
    "summary_nod_close",
)


@dataclass(frozen=True)
class PresentationStyleProfile:
    style_id: str
    label: str
    speaking_pace_wpm: int
    gesture_frequency: str
    head_nod_amplitude: float
    arm_emphasis_scale: float
    tone_description: str
    preferred_camera: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "style_id": self.style_id,
            "label": self.label,
            "speaking_pace_wpm": self.speaking_pace_wpm,
            "gesture_frequency": self.gesture_frequency,
            "head_nod_amplitude": self.head_nod_amplitude,
            "arm_emphasis_scale": self.arm_emphasis_scale,
            "tone_description": self.tone_description,
            "preferred_camera": self.preferred_camera,
        }


PRESENTATION_STYLES: dict[str, PresentationStyleProfile] = {
    "professional_teacher": PresentationStyleProfile(
        style_id="professional_teacher",
        label="Professional Teacher",
        speaking_pace_wpm=132,
        gesture_frequency="measured",
        head_nod_amplitude=0.11,
        arm_emphasis_scale=0.85,
        tone_description="Structured, encouraging classroom mentor using clear signposting and board gaze.",
        preferred_camera="young_master",
    ),
    "technology_presenter": PresentationStyleProfile(
        style_id="technology_presenter",
        label="Technology Presenter",
        speaking_pace_wpm=148,
        gesture_frequency="crisp",
        head_nod_amplitude=0.14,
        arm_emphasis_scale=1.0,
        tone_description="Confident keynote communicator highlighting architecture diagrams and metrics.",
        preferred_camera="overview",
    ),
    "documentary_narrator": PresentationStyleProfile(
        style_id="documentary_narrator",
        label="Documentary Narrator",
        speaking_pace_wpm=118,
        gesture_frequency="restrained",
        head_nod_amplitude=0.07,
        arm_emphasis_scale=0.55,
        tone_description="Measured, reflective storyteller anchored by deliberate pauses and subtle gaze shifts.",
        preferred_camera="young_master",
    ),
    "motivational_educator": PresentationStyleProfile(
        style_id="motivational_educator",
        label="Motivational Educator",
        speaking_pace_wpm=152,
        gesture_frequency="expressive",
        head_nod_amplitude=0.18,
        arm_emphasis_scale=1.18,
        tone_description="High-energy catalyst using open palms and decisive forward lean on takeaways.",
        preferred_camera="young_master",
    ),
    "friendly_explainer": PresentationStyleProfile(
        style_id="friendly_explainer",
        label="Friendly Explainer",
        speaking_pace_wpm=138,
        gesture_frequency="conversational",
        head_nod_amplitude=0.13,
        arm_emphasis_scale=0.92,
        tone_description="Approachable peer breaking complex concepts into everyday analogies.",
        preferred_camera="overview",
    ),
}


class CharacterIntelligenceController:
    """Controls Young Master 2.0 persona, presentation styles, and strictly validated animation cues."""

    def __init__(self, available_clips: tuple[str, ...] | list[str] | None = None) -> None:
        clips = list(available_clips) if available_clips is not None else list(DEFAULT_LOADED_RIG_CLIPS)
        self.available_clips: list[str] = [c for c in clips if isinstance(c, str) and c.strip()]

    def get_personality_profile(self, style_id: str = "professional_teacher") -> dict[str, Any]:
        style = PRESENTATION_STYLES.get(style_id, PRESENTATION_STYLES["professional_teacher"])
        return {
            **YOUNG_MASTER_CHARACTER_SPEC,
            "active_style": style.to_dict(),
            "available_styles": [s.to_dict() for s in PRESENTATION_STYLES.values()],
            "loaded_rig_clips": list(self.available_clips),
        }

    def select_clip(self, requested_clip: str) -> dict[str, Any]:
        """Return a guaranteed-valid clip present on the loaded model, with explicit fallback tracking."""
        if requested_clip in self.available_clips:
            return {
                "requested_clip": requested_clip,
                "selected_clip": requested_clip,
                "valid": True,
                "fallback_used": False,
                "fallback_reason": None,
            }

        fallback_clip = (
            "idle_stance"
            if "idle_stance" in self.available_clips
            else (self.available_clips[0] if self.available_clips else "static_neutral_pose")
        )
        return {
            "requested_clip": requested_clip,
            "selected_clip": fallback_clip,
            "valid": bool(self.available_clips),
            "fallback_used": True,
            "fallback_reason": (
                f"Clip '{requested_clip}' is absent from loaded model clips {self.available_clips}; "
                f"fell back to '{fallback_clip}'."
            ),
        }

    def plan_timeline_behavior(
        self,
        *,
        scenes: list[dict[str, Any]],
        style_id: str = "professional_teacher",
        language: str = "en",
    ) -> dict[str, Any]:
        """Generate deterministic, validated animation & gaze timeline shared by Three.js preview and video factory."""
        style = PRESENTATION_STYLES.get(style_id, PRESENTATION_STYLES["professional_teacher"])
        cues: list[dict[str, Any]] = []
        fallbacks: list[dict[str, Any]] = []
        cursor = 0.0

        for idx, scene in enumerate(scenes):
            dur = float(scene.get("duration_seconds", 6.0))
            scene_type = str(scene.get("beat_type", "explanation")).lower()
            has_diagram = bool(scene.get("has_diagram", False))

            if idx == 0 or scene_type == "intro":
                requested = "intro_wave_welcome"
                gaze_target = "camera_lens"
                rule = "intro_gesture"
            elif has_diagram or scene_type == "diagram":
                requested = "diagram_gaze_point"
                gaze_target = "studio_diagram_board"
                rule = "diagram_gaze"
            elif scene_type in {"key_fact", "emphasis", "quiz"}:
                requested = "key_fact_emphasis"
                gaze_target = "camera_lens"
                rule = "key_fact_emphasis"
            elif idx == len(scenes) - 1 or scene_type == "outro":
                requested = "summary_nod_close"
                gaze_target = "camera_lens"
                rule = "closing_nod"
            else:
                requested = "idle_stance"
                gaze_target = "camera_lens"
                rule = "idle_return"

            clip_choice = self.select_clip(requested)
            if clip_choice["fallback_used"]:
                fallbacks.append(clip_choice)

            cues.append(
                {
                    "cue_index": idx,
                    "scene_id": scene.get("scene_id", f"SCN-{idx + 1:02d}"),
                    "start_sec": round(cursor, 2),
                    "end_sec": round(cursor + dur, 2),
                    "rule_trigger": rule,
                    "clip_name": clip_choice["selected_clip"],
                    "gaze_target": gaze_target,
                    "head_nod_amplitude": style.head_nod_amplitude,
                    "arm_emphasis_scale": style.arm_emphasis_scale,
                    "speaking_pace_wpm": style.speaking_pace_wpm,
                    "return_to_idle_at_sec": round(max(cursor, cursor + dur - 0.8), 2),
                    "rtl_cue_alignment": language.lower() in {"he", "ar"},
                }
            )
            cursor += dur

        return {
            "character_id": YOUNG_MASTER_CHARACTER_SPEC["character_id"],
            "continuity_locked": True,
            "style": style.to_dict(),
            "loaded_rig_clips": list(self.available_clips),
            "cues": cues,
            "fallbacks_applied": fallbacks,
            "all_clips_valid": all(
                c["clip_name"] in self.available_clips or c["clip_name"] == "static_neutral_pose"
                for c in cues
            ),
        }
