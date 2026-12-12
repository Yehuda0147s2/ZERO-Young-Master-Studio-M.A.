# Project Architecture — ZERO 2.0 Autonomous Creative Ecosystem

## Subsystem Map

1. **Core Orchestration & Lifecycle (`core/`)**
   - `config.py`: Hardware-aware settings (`MOBILE` / `DESKTOP` profile detection, RAM caps, path roots).
   - `orchestrator.py`: Central `ZeroOrchestrator` wiring all 25 agents, director pipeline, audio studio, shorts autopilot, learning courses, 3D templates, architecture studio, provider ecosystem, and quality center.
   - `agent_orchestrator_v2.py`: `ZeroAgentOrchestrator` enforcing DAG dependencies, strict input/output schemas, role permissions, retries, and `MOBILE` sequential (`workers=1`) vs `DESKTOP` bounded execution.
   - `project_manager.py`: SQLite + disk workspaces, tagging, duplication, archive flags, checkpoint versions, storage sizing, and portable JSON backup/restore bundles.
2. **25-Agent Workforce & Communication (`agents/`, `communication/`)**
   - `agents/`: 10 Core Directors + 15 Specialists (`LEARNING_RESEARCHER`, `EDUCATIONAL_DESIGNER`, `VIDEO_DIRECTOR`, `CINEMATOGRAPHER`, `ANIMATION_DIRECTOR_3D`, `CHARACTER_PERSONALITY`, `MUSIC_PRODUCER`, `SOUND_DESIGNER`, `SUBTITLE_SPECIALIST`, `VFX_ARTIST`, `ARCHITECT_DESIGNER`, `QUALITY_ANALYST`, `COPYRIGHT_CHECKER`, `PERFORMANCE_OPTIMIZER`, `PROJECT_RECOVERY`).
   - `communication/`: `EchoMessageBus` with idempotency keys, correlation IDs, handoff envelopes, and persistent SQLite logs.
3. **14-Stage Autonomous Production Director (`director/production_director.py`)**
   - Orchestrates `audience_analysis` -> `learning_objectives` -> `research` -> `script_writing` -> `scene_breakdown` -> `visual_specifications` -> `character_behavior` -> `narration_spec` -> `music_audio` -> `subtitles` -> `shared_timeline` -> `quality_assurance` -> `master_video` -> `review_and_shorts`.
   - Checkpoints every completed stage to `director_runs` + `shared_timelines`, supports `modify_stage()`, simulated interruptions (`INTERRUPTED`), and exact `resume_run()`.
4. **Character Intelligence (`character/intelligence.py`)**
   - `CharacterIntelligenceController` supporting 5 presentation styles (`professional_teacher`, `technology_presenter`, `documentary_narrator`, `motivational_educator`, `friendly_explainer`), timeline gesture cues, gaze tracking, and strict clip validation against loaded rig animations.
5. **Music & Audio Intelligence (`audio/music_studio.py`)**
   - Pure-Python SMF Format-1 `.mid` composer, separated WAV stem synthesizer (`stem_melody.wav`, `stem_bass.wav`, `stem_sfx.wav`), mastered `06_soundtrack_master.wav`, and genuine 16-bit PCM analyzer (duration, peak/RMS dBFS, silence ratio, clipping samples).
6. **Shorts Autopilot 2.0 (`factory/shorts_autopilot.py`, `factory/media_pipeline.py`)**
   - Renders real `9:16` (`720x1280`) and `1:1` (`720x720`) MP4 variations for YouTube Shorts, Instagram Reels, TikTok, and Facebook Reels with safe-area coordinates, SVG thumbnails, scene-hash caching, and `PENDING_REVIEW` gate.
7. **Educational Course Engine (`learning/course_engine.py`)**
   - Produces full courses, objectives, worked examples, SVG diagrams, adaptive complexity remediation notes, quizzes, and explicitly separated verified factual claims with citations.
8. **3D World Builder & Architecture Studio Pro (`world/`)**
   - 10 procedural scene templates (`classroom` .. `cinematic_documentary`), glTF 2.0 exporter, Visual Asset Inspector (`asset_registry`), and Architecture Studio Pro (1–6 floor parametric glTF, `m`/`ft` conversion, `day`/`sunset`/`night` lighting, camera bookmarks, cutaway flags, static `client_presentation.html`, and Reference Comparison ledger).
9. **Provider Registry & Quality Control (`integrations/providers/ecosystem_registry.py`, `quality/quality_center.py`)**
   - Real hardware/binary/endpoint probes across all 9 categories + automated multi-layer audits with backup-before-repair and post-repair verification.
10. **Web Studio Bridge (`server.ts`, `src/`)**
    - Allowlisted Python CLI bridge (`parseSafeZeroCommand`), confined `/api/artifact` streaming (`.mp4`, `.wav`, `.mid`, `.gltf`, `.svg`, `.html`), Three.js multi-mode WebGL viewport, Command Center UI, Media/Learning studio, and QA panels.
