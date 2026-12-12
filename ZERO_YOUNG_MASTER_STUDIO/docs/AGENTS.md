# Digital Workforce Agents (10 Registered)

| # | Agent ID | Role | Workspace Room | Primary Output Artifacts |
| --- | --- | --- | --- | --- |
| 01 | `ZERO` | Executive Director | ZERO Command Center | `00_production_plan.json` |
| 02 | `ECHO` | Communication Director | ECHO Communication Center | `echo_communication_audit.json` |
| 03 | `NOVA` | Research Specialist | NOVA Research Lab | `01_research_brief.md`, `01_source_references.json` |
| 04 | `ATLAS` | 3D World Architect | ATLAS Architecture Studio | `03_scene_blueprint.json` |
| 05 | `PIXEL` | Visual Designer | PIXEL Creative Studio | `02_visual_identity.json`, `02_thumbnail_draft.svg` |
| 06 | `MOTION` | Animation Director | MOTION Animation Stage | `04_animation_timeline.json` |
| 07 | `VOX` | Voice and Audio Director | VOX Audio Studio | `05_narration_script.md`, `05_subtitles.srt` |
| 08 | `EDITOR` | Video Production Specialist | EDITOR Production Room | `06_edit_manifest.json` |
| 09 | `SENTINEL` | Quality and Verification Specialist | SENTINEL Quality Lab | `07_qa_report.json` |
| 10 | `PUBLISHER` | Content Distribution Specialist | PUBLISHER Distribution Center | `08_distribution_package.json` |

## Phase 3 Intelligence & Permissions
Each of the 10 agents loads its dedicated system prompt from `agents/prompts/<agent>.md`, executes tools through `ToolRegistry` under its declared `permissions`, maintains token-bounded short-term conversation turns in `conversation_memory`, and queries `agent_memory` / `project_memory` via `MemoryManager`.

## Permanent Character Lock — YOUNG MASTER
- Age: 28, male teacher
- Hair: Short black curly hair
- Eyewear: Glasses; Facial hair: Goatee
- Wardrobe: Blue and gold jacket, black shirt, dark trousers, sneakers
