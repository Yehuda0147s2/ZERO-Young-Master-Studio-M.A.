"""Main entrypoint for the `zero` CLI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

STUDIO_ROOT = Path(__file__).resolve().parent.parent
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from cli.commands.agents import (
    run_agent_execute,
    run_agent_execute_task,
    run_agent_think,
    run_agents_collaborate,
    run_agents_list,
    run_agents_status,
)
from cli.commands.ai import (
    run_ai_infer,
    run_ai_models_inspect,
    run_ai_models_list,
    run_ai_models_load,
    run_ai_models_register,
    run_ai_models_test,
    run_ai_models_unload,
    run_ai_provider_set,
    run_ai_provider_status,
    run_ai_providers,
    run_ai_status,
)
from cli.commands.doctor import run_doctor
from cli.commands.echo import run_echo_history, run_echo_send, run_echo_status
from cli.commands.ecosystem import (
    run_agents_workforce,
    run_arch_demo,
    run_director_list,
    run_director_modify,
    run_director_produce,
    run_director_resume,
    run_director_show,
    run_learn_course,
    run_learn_list,
    run_music_analyze,
    run_music_compose,
    run_project_archive,
    run_project_backup,
    run_project_duplicate,
    run_project_restore,
    run_project_search,
    run_project_tag,
    run_project_version,
    run_providers_catalog,
    run_quality_audit,
    run_quality_list,
    run_quality_repair,
    run_shorts_generate,
    run_world_assets,
    run_world_export_template,
    run_world_templates,
)
from cli.commands.evolution import run_evolution_inspect, run_evolution_test
from cli.commands.factory import (
    run_factory_remake,
    run_factory_research,
    run_factory_styles,
    run_factory_video,
)
from cli.commands.init import run_init
from cli.commands.memory import run_memory_inspect, run_memory_search
from cli.commands.ollama import (
    run_ollama_chat,
    run_ollama_embeddings,
    run_ollama_inspect,
    run_ollama_models,
    run_ollama_pull,
    run_ollama_remote_configure,
    run_ollama_running,
    run_ollama_status,
    run_ollama_test,
)
from cli.commands.project import (
    run_project_create,
    run_project_list,
    run_project_run,
    run_project_show,
)
from cli.commands.status import run_config_show, run_logs, run_status
from cli.commands.world import run_world_characters, run_world_export, run_world_status
from core.permissions import SecurityViolationError, validate_identifier
from core.task_manager import TaskValidationError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zero",
        description="ZERO — YOUNG MASTER STUDIO | Autonomous Multi-Agent Creative Platform (CLI)",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version="ZERO — YOUNG MASTER STUDIO 2.0.1",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    sub.add_parser("init", help="Initialize SQLite database, directories, and 10 agents.")
    sub.add_parser("status", help="Show system status, counts, ECHO health, and hardware metrics.")
    sub.add_parser("doctor", help="Run system and dependency diagnostics.")
    sub.add_parser("help", help="Display complete CLI help.")

    logs_p = sub.add_parser("logs", help="Display persistent system logs.")
    logs_p.add_argument("--limit", type=int, default=30, help="Maximum log entries to return.")
    logs_p.add_argument("--level", type=str, default=None, help="Filter by level (INFO, WARNING, ERROR).")

    cfg_p = sub.add_parser("config", help="Configuration commands.")
    cfg_sub = cfg_p.add_subparsers(dest="config_cmd")
    cfg_sub.add_parser("show", help="Display safe local configuration values.")

    # `zero ai ...`
    ai_p = sub.add_parser("ai", help="AI providers (Ollama / llama.cpp) and local GGUF model management.")
    ai_sub = ai_p.add_subparsers(dest="ai_cmd")
    ai_sub.add_parser("status", help="Show local AI runtime, resource budget, and loaded models.")
    ai_sub.add_parser("providers", help="List available AI providers (Ollama Dual + llama.cpp).")
    ai_prov_p = ai_sub.add_parser("provider", help="Inspect or switch the active AI provider.")
    ai_prov_sub = ai_prov_p.add_subparsers(dest="provider_cmd")
    ai_prov_sub.add_parser("status", help="Show detailed provider configuration and endpoint health.")
    ai_prov_set = ai_prov_sub.add_parser("set", help="Set active AI provider (ollama, llama.cpp, remote-ollama, local-ollama).")
    ai_prov_set.add_argument("provider", help="Provider identifier.")
    ai_prov_set.add_argument("--fallback", default=None, help="Optional fallback provider (ollama, llama.cpp, none).")

    ai_models_p = ai_sub.add_parser("models", help="Manage local GGUF models.")
    ai_models_sub = ai_models_p.add_subparsers(dest="models_cmd")
    ai_models_sub.add_parser("list", help="List registered and discovered GGUF models.")
    ai_mod_ins = ai_models_sub.add_parser("inspect", help="Inspect a registered GGUF model.")
    ai_mod_ins.add_argument("model", help="Model ID or name.")
    ai_mod_reg = ai_models_sub.add_parser("register", help="Register a local GGUF model file.")
    ai_mod_reg.add_argument("path", help="Filesystem path to .gguf model file.")
    ai_mod_reg.add_argument("--name", default=None, help="Optional model alias.")
    ai_mod_reg.add_argument("--ctx", type=int, default=None, help="Optional context length override.")
    ai_mod_tst = ai_models_sub.add_parser("test", help="Validate and run an inference test on a model.")
    ai_mod_tst.add_argument("model", help="Model ID or name.")
    ai_mod_load = ai_models_sub.add_parser("load", help="Mark/load a registered model under resource limits.")
    ai_mod_load.add_argument("model", help="Model ID or name.")
    ai_mod_unload = ai_models_sub.add_parser("unload", help="Unload active model(s) to free RAM.")
    ai_mod_unload.add_argument("model", nargs="?", default=None, help="Optional model ID or name.")
    ai_infer_p = ai_sub.add_parser("infer", help="Run direct local inference against a registered GGUF model.")
    ai_infer_p.add_argument("model", help="Model ID or name.")
    ai_infer_p.add_argument("prompt", help="Prompt text for local inference.")
    ai_infer_p.add_argument("--system", default="", help="Optional system prompt.")
    ai_infer_p.add_argument("--max-tokens", type=int, default=256, help="Maximum generated tokens.")
    ai_infer_p.add_argument("--ctx", type=int, default=None, help="Optional context length.")
    ai_infer_p.add_argument("--threads", type=int, default=None, help="CPU threads override.")
    ai_infer_p.add_argument("--timeout", type=int, default=None, help="Inference timeout seconds.")
    ai_infer_p.add_argument("--temp", type=float, default=0.2, help="Sampling temperature.")

    # `zero ollama ...`
    ol_p = sub.add_parser("ollama", help="Dual Ollama runtime (Remote Primary + Local Experimental).")
    ol_sub = ol_p.add_subparsers(dest="ollama_cmd")
    ol_sub.add_parser("status", help="Show combined Dual Ollama status.")
    ol_loc_p = ol_sub.add_parser("local", help="Local Ollama endpoint commands (experimental on Android).")
    ol_loc_sub = ol_loc_p.add_subparsers(dest="ollama_local_cmd")
    ol_loc_sub.add_parser("status", help="Check Local Ollama availability.")

    ol_rem_p = ol_sub.add_parser("remote", help="Remote Ollama endpoint commands (recommended primary path).")
    ol_rem_sub = ol_rem_p.add_subparsers(dest="ollama_remote_cmd")
    ol_rem_sub.add_parser("status", help="Check Remote Ollama reachability and TLS/auth configuration.")
    ol_rem_cfg = ol_rem_sub.add_parser("configure", help="Configure Remote Ollama endpoint securely.")
    ol_rem_cfg.add_argument("--url", default=None, help="Remote Ollama base URL (e.g. http://192.168.1.50:11434 or https://...).")
    ol_rem_cfg.add_argument("--model", default=None, help="Default Ollama model name.")
    ol_rem_cfg.add_argument("--embedding-model", default=None, help="Default Ollama embedding model.")
    ol_rem_cfg.add_argument("--verify-tls", dest="verify_tls", action="store_true", default=None, help="Verify TLS certificates (default).")
    ol_rem_cfg.add_argument("--no-verify-tls", dest="verify_tls", action="store_false", help="Disable TLS verification (trusted private test/tunnel only).")
    ol_rem_cfg.add_argument("--timeout", type=int, default=None, help="Request timeout in seconds.")
    ol_rem_cfg.add_argument("--prompt-token", action="store_true", help="Prompt interactively for Bearer token without echoing.")
    ol_rem_cfg.add_argument("--token-env", default=None, help="Read Bearer token from named environment variable.")
    ol_rem_cfg.add_argument("--clear-token", action="store_true", help="Remove stored remote Bearer token.")
    ol_rem_cfg.add_argument("--allow-insecure-http", action="store_true", default=None, help="Acknowledge HTTP over trusted private network.")
    ol_rem_cfg.add_argument("--allow-public-remote", action="store_true", default=None, help="Allow authenticated HTTPS public remote IP.")
    ol_rem_cfg.add_argument("--selection-mode", default=None, help="preferred, manual, local, or remote.")
    ol_rem_cfg.add_argument("--fallback-enabled", action="store_true", default=None, help="Enable explicit fallback endpoint.")
    ol_rem_cfg.add_argument("--fallback-endpoint", default=None, help="Fallback endpoint: local, remote, or none.")

    ol_models_p = ol_sub.add_parser("models", help="List available Ollama models.")
    ol_models_p.add_argument("--mode", choices=["local", "remote"], default=None, help="Target Ollama endpoint.")
    ol_run_p = ol_sub.add_parser("running", help="List models currently loaded in Ollama memory (/api/ps).")
    ol_run_p.add_argument("--mode", choices=["local", "remote"], default=None, help="Target Ollama endpoint.")
    ol_ins_p = ol_sub.add_parser("inspect", help="Inspect Ollama model metadata and capabilities.")
    ol_ins_p.add_argument("model", help="Ollama model name.")
    ol_ins_p.add_argument("--mode", choices=["local", "remote"], default=None, help="Target Ollama endpoint.")
    ol_pull_p = ol_sub.add_parser("pull", help="Pull an Ollama model (requires explicit confirmation).")
    ol_pull_p.add_argument("model", help="Ollama model name.")
    ol_pull_p.add_argument("--mode", choices=["local", "remote"], default=None, help="Target Ollama endpoint.")
    ol_pull_p.add_argument("--yes", action="store_true", help="Confirm model download non-interactively.")
    ol_tst_p = ol_sub.add_parser("test", help="Run a diagnostic chat test against an Ollama model.")
    ol_tst_p.add_argument("model", help="Ollama model name.")
    ol_tst_p.add_argument("--mode", choices=["local", "remote"], default=None, help="Target Ollama endpoint.")
    ol_chat_p = ol_sub.add_parser("chat", help="Send a prompt to an Ollama model.")
    ol_chat_p.add_argument("model", help="Ollama model name.")
    ol_chat_p.add_argument("prompt", help="User prompt.")
    ol_chat_p.add_argument("--mode", choices=["local", "remote"], default=None, help="Target Ollama endpoint.")
    ol_chat_p.add_argument("--system", default="", help="Optional system prompt.")
    ol_chat_p.add_argument("--stream", action="store_true", help="Stream NDJSON chunks incrementally.")
    ol_chat_p.add_argument("--json-format", action="store_true", help="Request structured JSON output.")
    ol_chat_p.add_argument("--max-tokens", type=int, default=256, help="Max generated tokens.")
    ol_emb_p = ol_sub.add_parser("embeddings", help="Generate vector embeddings via Ollama.")
    ol_emb_p.add_argument("model", help="Embedding model name.")
    ol_emb_p.add_argument("text", help="Input text to embed.")
    ol_emb_p.add_argument("--mode", choices=["local", "remote"], default=None, help="Target Ollama endpoint.")
    ol_emb_p.add_argument("--store-key", default=None, help="Optional memory key to store embedding in SQLite.")

    # `zero agents ...`
    agents_p = sub.add_parser("agents", help="Manage and run the 10 studio agents.")
    agents_sub = agents_p.add_subparsers(dest="agents_cmd")
    agents_sub.add_parser("list", help="Display all registered agents.")
    agents_sub.add_parser("status", help="Show agent health and digital-human behavior state.")
    agents_run_p = agents_sub.add_parser("run", help="Execute an ad-hoc task for an agent.")
    agents_run_p.add_argument("agent_id", help="Agent ID (e.g., NOVA, ZERO, PIXEL).")
    agents_run_p.add_argument("--objective", default=None, help="Optional objective text.")
    agents_collab_p = agents_sub.add_parser("collaborate", help="Run ECHO-coordinated multi-agent collaboration.")
    agents_collab_p.add_argument("project_id", help="Project ID to collaborate on.")
    agents_collab_p.add_argument("--resume", dest="resume_collab_id", default=None, help="Optional interrupted collab_id to resume.")
    agents_sub.add_parser("workforce", help="Show full 25-agent ZERO 2.0 workforce (10 core + 15 specialists) and concurrency policy.")

    # `zero agent ...` (singular intelligence commands)
    agent_p = sub.add_parser("agent", help="Single-agent reasoning and task execution commands.")
    agent_sub = agent_p.add_subparsers(dest="agent_cmd")
    agent_think_p = agent_sub.add_parser("think", help="Invoke role-specific reasoning via local AI.")
    agent_think_p.add_argument("agent_id", help="Agent ID (e.g., NOVA).")
    agent_think_p.add_argument("prompt", help="Reasoning prompt.")
    agent_think_p.add_argument("--project", dest="project_id", default=None, help="Optional project context.")
    agent_exec_p = agent_sub.add_parser("execute", help="Execute a specific assigned task for an agent.")
    agent_exec_p.add_argument("agent_id", help="Agent ID.")
    agent_exec_p.add_argument("task_id", help="Task ID (e.g., TSK-XXXXXXXX).")

    # `zero memory ...`
    mem_p = sub.add_parser("memory", help="Inspect and search persistent SQLite memory.")
    mem_sub = mem_p.add_subparsers(dest="memory_cmd")
    mem_sub.add_parser("inspect", help="Display memory counts and recent conversation turns.")
    mem_search_p = mem_sub.add_parser("search", help="Search across agent, project, conversation, and task memory.")
    mem_search_p.add_argument("query", help="Search substring.")
    mem_search_p.add_argument("--limit", type=int, default=20, help="Max results.")

    echo_p = sub.add_parser("echo", help="ECHO multi-agent communication commands.")
    echo_sub = echo_p.add_subparsers(dest="echo_cmd")
    echo_sub.add_parser("status", help="Display ECHO communication bus status.")
    echo_hist = echo_sub.add_parser("history", help="Display persistent ECHO message history.")
    echo_hist.add_argument("--project", dest="project_id", default=None, help="Filter by project ID.")
    echo_hist.add_argument("--agent", dest="agent_id", default=None, help="Filter by agent ID.")
    echo_hist.add_argument("--limit", type=int, default=25, help="Max messages to display.")
    echo_send = echo_sub.add_parser("send", help="Send a structured message through ECHO.")
    echo_send.add_argument("--from", dest="sender", required=True, help="Sender agent ID.")
    echo_send.add_argument("--to", dest="receiver", required=True, help="Receiver agent ID or ALL.")
    echo_send.add_argument("--content", required=True, help="Message body.")
    echo_send.add_argument("--project", dest="project_id", default=None, help="Optional project ID.")

    proj_p = sub.add_parser("project", help="Create, inspect, and execute production projects.")
    proj_sub = proj_p.add_subparsers(dest="project_cmd")
    proj_create = proj_sub.add_parser("create", help="Create a new production project and plan tasks.")
    proj_create.add_argument("title", help="Project title.")
    proj_create.add_argument("--objective", default=None, help="Detailed production objective.")
    proj_sub.add_parser("list", help="List all projects.")
    proj_show = proj_sub.add_parser("show", help="Show project details, tasks, and memory.")
    proj_show.add_argument("project_id", help="Project ID (e.g., PRJ-XXXXXXXX).")
    proj_run = proj_sub.add_parser("run", help="Execute the multi-agent production pipeline.")
    proj_run.add_argument("project_id", help="Project ID to run.")
    proj_search = proj_sub.add_parser("search", help="Search projects with tags, archive status, and storage metrics.")
    proj_search.add_argument("--query", default="", help="Substring search.")
    proj_search.add_argument("--tag", default=None, help="Filter by tag.")
    proj_search.add_argument("--active-only", action="store_true", help="Exclude archived projects.")
    proj_tag = proj_sub.add_parser("tag", help="Add a tag to a project.")
    proj_tag.add_argument("project_id", help="Project ID.")
    proj_tag.add_argument("tag", help="Tag label.")
    proj_dup = proj_sub.add_parser("duplicate", help="Duplicate an existing project and outputs.")
    proj_dup.add_argument("project_id", help="Source project ID.")
    proj_dup.add_argument("--title", default=None, help="Optional title override.")
    proj_arch = proj_sub.add_parser("archive", help="Archive a project.")
    proj_arch.add_argument("project_id", help="Project ID.")
    proj_unarch = proj_sub.add_parser("unarchive", help="Restore an archived project.")
    proj_unarch.add_argument("project_id", help="Project ID.")
    proj_ver = proj_sub.add_parser("version", help="Save a project version snapshot.")
    proj_ver.add_argument("project_id", help="Project ID.")
    proj_ver.add_argument("--summary", default="Checkpoint snapshot", help="Version summary.")
    proj_bkp = proj_sub.add_parser("backup", help="Export project backup JSON bundle.")
    proj_bkp.add_argument("project_id", help="Project ID.")
    proj_bkp.add_argument("--path", default=None, help="Optional relative backup output path.")
    proj_rst = proj_sub.add_parser("restore", help="Restore a project from a backup JSON bundle.")
    proj_rst.add_argument("backup_path", help="Relative path to backup JSON bundle.")

    world_p = sub.add_parser("world", help="Virtual studio headquarters, 10 scene templates & Visual Asset Inspector.")
    world_sub = world_p.add_subparsers(dest="world_cmd")
    world_sub.add_parser("status", help="Display virtual headquarters rooms and agent states.")
    world_sub.add_parser("characters", help="List permanent and workforce character specs.")
    world_exp = world_sub.add_parser("export", help="Export glTF 2.0 3D Studio HQ scene.")
    world_exp.add_argument("--name", default="studio_hq.gltf", help="Output .gltf filename inside output/.")
    world_sub.add_parser("templates", help="List all 10 reusable 3D scene templates.")
    world_etpl = world_sub.add_parser("export-template", help="Export one of the 10 3D scene templates to glTF 2.0.")
    world_etpl.add_argument("template_id", help="Template ID (e.g., classroom, modern_studio, space_environment).")
    world_etpl.add_argument("--name", default=None, help="Optional output filename.")
    world_assets = world_sub.add_parser("assets", help="Visual Asset Inspector registry.")
    world_assets.add_argument("--project", dest="project_id", default=None, help="Filter by project ID.")

    fac_p = sub.add_parser("factory", help="Autonomous content & video production pipeline.")
    fac_sub = fac_p.add_subparsers(dest="factory_cmd")
    fac_res = fac_sub.add_parser("research", help="Run topic research via NOVA.")
    fac_res.add_argument("topic", help="Research topic.")
    fac_vid = fac_sub.add_parser("video", help="Run full multi-agent pre-production pipeline.")
    fac_vid.add_argument("topic", help="Video production topic.")
    fac_sub.add_parser("styles", help="List deterministic local FFmpeg video looks.")
    fac_remake = fac_sub.add_parser("remake", help="Create a styled MP4 derivative from a local source video.")
    fac_remake.add_argument("input", help="Path to a source video file.")
    fac_remake.add_argument("--style", choices=["cinematic", "noir", "cyberpunk", "vintage", "documentary", "music-video", "anime-inspired"], default="cinematic")
    fac_remake.add_argument("--output", default=None, help="Output MP4 path (relative paths are placed inside output/).")
    fac_remake.add_argument("--crf", type=int, default=20, help="H.264 quality setting (16-28).")

    # ZERO 2.0 Autonomous Production Ecosystem Commands
    dir_p = sub.add_parser("director", help="14-stage autonomous production director & recovery.")
    dir_sub = dir_p.add_subparsers(dest="director_cmd")
    dir_run = dir_sub.add_parser("run", aliases=["produce"], help="Run full 14-stage autonomous production from one natural-language request.")
    dir_run.add_argument("request_text", help="Natural-language production request.")
    dir_run.add_argument("--project", dest="project_id", default=None, help="Optional existing project ID.")
    dir_run.add_argument("--style", default=None, help="Optional Young Master presentation style override.")
    dir_run.add_argument("--template", default=None, help="Optional 3D scene template override.")
    dir_run.add_argument("--interrupt-after", dest="interrupt_after", default=None, help="Simulate clean interruption checkpoint after stage.")
    dir_res = dir_sub.add_parser("resume", help="Resume an interrupted director production run.")
    dir_res.add_argument("run_id", help="Director run ID (e.g., RUN-XXXXXXXX).")
    dir_res.add_argument("--interrupt-after", dest="interrupt_after", default=None, help="Optional interruption stage.")
    dir_lst = dir_sub.add_parser("list", help="List recent director runs.")
    dir_lst.add_argument("--limit", type=int, default=20, help="Max runs.")
    dir_shw = dir_sub.add_parser("show", help="Inspect a director run.")
    dir_shw.add_argument("run_id", help="Director run ID.")
    dir_mod = dir_sub.add_parser("modify", help="Modify a single stage payload without resetting the run.")
    dir_mod.add_argument("run_id", help="Director run ID.")
    dir_mod.add_argument("stage", help="Stage name.")
    dir_mod.add_argument("updates_json", help="JSON object with stage updates.")

    sh_p = sub.add_parser("shorts", help="Shorts Autopilot 2.0 multi-platform vertical clip generator.")
    sh_sub = sh_p.add_subparsers(dest="shorts_cmd")
    sh_gen = sh_sub.add_parser("generate", help="Generate multi-platform Shorts/Reels from a project.")
    sh_gen.add_argument("project_id", help="Source project ID.")
    sh_gen.add_argument("--aspect", choices=["9:16", "1:1"], default=None, help="Aspect ratio override.")
    sh_gen.add_argument("--count", type=int, default=4, help="Number of platform variations (1-4).")

    mus_p = sub.add_parser("music", help="Modular MIDI + WAV Music Studio & Audio Intelligence.")
    mus_sub = mus_p.add_subparsers(dest="music_cmd")
    mus_cmp = mus_sub.add_parser("compose", help="Compose SMF Type-1 MIDI + separated WAV stems + master mix.")
    mus_cmp.add_argument("topic", help="Composition topic or seed.")
    mus_cmp.add_argument("--project", dest="project_id", default=None, help="Optional target project ID.")
    mus_cmp.add_argument("--mood", default="educational_inspiring", help="Mood preset.")
    mus_cmp.add_argument("--duration", type=float, default=12.0, help="Duration seconds (4-45).")
    mus_ana = mus_sub.add_parser("analyze", help="Analyze WAV loudness, peak dBFS, silence, and clipping.")
    mus_ana.add_argument("wav_path", help="Relative path to .wav file.")

    lrn_p = sub.add_parser("learn", help="Educational Intelligence & Course Curriculum Engine.")
    lrn_sub = lrn_p.add_subparsers(dest="learn_cmd")
    lrn_crs = lrn_sub.add_parser("course", help="Generate complete course with modules, SVG diagrams, quizzes & verified claims.")
    lrn_crs.add_argument("topic", help="Course topic.")
    lrn_crs.add_argument("--audience", default="Curious adult and high-school learners", help="Target audience.")
    lrn_crs.add_argument("--difficulty", choices=["beginner", "intermediate", "advanced"], default="intermediate", help="Difficulty level.")
    lrn_crs.add_argument("--lang", default="en", help="Language code (en, he).")
    lrn_crs.add_argument("--project", dest="project_id", default=None, help="Optional target project ID.")
    lrn_sub.add_parser("list", help="List generated courses.")

    arch_p = sub.add_parser("arch", help="Architecture Studio Pro parametric presentation generator.")
    arch_sub = arch_p.add_subparsers(dest="arch_cmd")
    arch_demo = arch_sub.add_parser("demo", help="Generate multi-floor architecture glTF, HTML review, and reference ledger.")
    arch_demo.add_argument("--name", default="Civic Learning Pavilion", help="Building / project name.")
    arch_demo.add_argument("--floors", type=int, default=3, help="Number of floors (1-6).")
    arch_demo.add_argument("--unit", choices=["m", "ft"], default="m", help="Measurement unit.")
    arch_demo.add_argument("--lighting", choices=["day", "sunset", "night"], default="day", help="Lighting preset.")
    arch_demo.add_argument("--active-floor", dest="active_floor", type=int, default=None, help="Active floor focus.")
    arch_demo.add_argument("--cutaway", action="store_true", help="Enable cutaway mode.")
    arch_demo.add_argument("--material", default="travertine_stone", help="Primary facade material.")
    arch_demo.add_argument("--project", dest="project_id", default=None, help="Optional target project ID.")

    prov_p = sub.add_parser("providers", help="Unified open-source ecosystem provider registry (9 categories).")
    prov_sub = prov_p.add_subparsers(dest="providers_cmd")
    prov_cat = prov_sub.add_parser("catalog", help="List all 9 capability categories with license and probe status.")
    prov_cat.add_argument("--probe", action="store_true", help="Actively probe network endpoints.")

    qa_p = sub.add_parser("quality", help="Automated Quality Control Center & Backup-Before-Repair.")
    qa_sub = qa_p.add_subparsers(dest="quality_cmd")
    qa_aud = qa_sub.add_parser("audit", help="Run system and optional project quality checks.")
    qa_aud.add_argument("--project", dest="project_id", default=None, help="Optional project ID to audit deeply.")
    qa_rep = qa_sub.add_parser("repair", help="Snapshot project backup, apply reversible repairs, and run mandatory retest.")
    qa_rep.add_argument("project_id", help="Project ID to repair.")
    qa_sub.add_parser("list", help="List recent quality audit records.")

    evo_p = sub.add_parser("evolution", help="Codebase inspection and self-test suite.")
    evo_sub = evo_p.add_subparsers(dest="evolution_cmd")
    evo_sub.add_parser("inspect", help="Inspect repository Python modules and Git status.")
    evo_sub.add_parser("test", help="Run the full unittest test suite.")

    return parser


_RANGE_LIMITS: dict[str, tuple[float, float, str]] = {
    "limit": (1, 500, "--limit"),
    "count": (1, 4, "--count"),
    "floors": (1, 6, "--floors"),
    "duration": (4.0, 45.0, "--duration"),
    "max_tokens": (1, 32768, "--max-tokens"),
    "ctx": (256, 131072, "--ctx"),
    "threads": (1, 128, "--threads"),
    "timeout": (1, 3600, "--timeout"),
    "temp": (0.0, 2.0, "--temp"),
}


def _validate_cli_args(args: argparse.Namespace) -> None:
    """Enforce backend argument type, range, null-byte, and length boundaries independent of UI."""
    for key, value in vars(args).items():
        if isinstance(value, str):
            if "\0" in value:
                raise SecurityViolationError(f"Null byte rejected in CLI argument {key!r}.")
            if len(value) > 2000:
                raise ValueError(f"Argument {key!r} exceeds maximum length of 2000 characters.")
        if key in _RANGE_LIMITS and value is not None:
            low, high, flag = _RANGE_LIMITS[key]
            if float(value) < low or float(value) > high:
                raise ValueError(f"{flag} must be between {low} and {high} (received {value}).")

    active_floor = getattr(args, "active_floor", None)
    if active_floor is not None:
        floors = getattr(args, "floors", 6)
        if active_floor < 1 or active_floor > floors:
            raise ValueError(f"--active-floor must be between 1 and {floors} (received {active_floor}).")

    for id_attr in ("project_id", "run_id", "agent_id", "task_id", "template_id"):
        id_val = getattr(args, id_attr, None)
        if isinstance(id_val, str) and id_val:
            validate_identifier(id_val, id_attr)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    as_json = bool(getattr(args, "json", False))

    try:
        _validate_cli_args(args)
        cmd = args.command
        if cmd is None or cmd == "help":
            parser.print_help()
            return 0
        if cmd == "init":
            return run_init(as_json=as_json)
        if cmd == "status":
            return run_status(as_json=as_json)
        if cmd == "doctor":
            return run_doctor(as_json=as_json)
        if cmd == "logs":
            return run_logs(limit=args.limit, level=args.level, as_json=as_json)
        if cmd == "config":
            if args.config_cmd == "show":
                return run_config_show(as_json=as_json)
            parser.parse_args(["config", "--help"])
            return 0
        if cmd == "ai":
            if args.ai_cmd == "status":
                return run_ai_status(as_json=as_json)
            if args.ai_cmd == "providers":
                return run_ai_providers(as_json=as_json)
            if args.ai_cmd == "provider":
                if args.provider_cmd == "status":
                    return run_ai_provider_status(as_json=as_json)
                if args.provider_cmd == "set":
                    return run_ai_provider_set(args.provider, fallback_provider=args.fallback, as_json=as_json)
                parser.parse_args(["ai", "provider", "--help"])
                return 0
            if args.ai_cmd == "models":
                if args.models_cmd == "list":
                    return run_ai_models_list(as_json=as_json)
                if args.models_cmd == "inspect":
                    return run_ai_models_inspect(args.model, as_json=as_json)
                if args.models_cmd == "register":
                    return run_ai_models_register(args.path, name=args.name, ctx=args.ctx, as_json=as_json)
                if args.models_cmd == "test":
                    return run_ai_models_test(args.model, as_json=as_json)
                if args.models_cmd == "load":
                    return run_ai_models_load(args.model, as_json=as_json)
                if args.models_cmd == "unload":
                    return run_ai_models_unload(args.model, as_json=as_json)
                parser.parse_args(["ai", "models", "--help"])
                return 0
            if args.ai_cmd == "infer":
                return run_ai_infer(
                    model_ref=args.model,
                    prompt=args.prompt,
                    system_prompt=args.system,
                    max_tokens=args.max_tokens,
                    ctx=args.ctx,
                    threads=args.threads,
                    timeout=args.timeout,
                    temp=args.temp,
                    as_json=as_json,
                )
            parser.parse_args(["ai", "--help"])
            return 0
        if cmd == "ollama":
            if args.ollama_cmd == "status":
                return run_ollama_status(mode=None, as_json=as_json)
            if args.ollama_cmd == "local":
                if args.ollama_local_cmd == "status":
                    return run_ollama_status(mode="local", as_json=as_json)
                parser.parse_args(["ollama", "local", "--help"])
                return 0
            if args.ollama_cmd == "remote":
                if args.ollama_remote_cmd == "status":
                    return run_ollama_status(mode="remote", as_json=as_json)
                if args.ollama_remote_cmd == "configure":
                    return run_ollama_remote_configure(
                        base_url=args.url,
                        default_model=args.model,
                        embedding_model=args.embedding_model,
                        verify_tls=args.verify_tls,
                        timeout_seconds=args.timeout,
                        prompt_token=args.prompt_token,
                        token_env=args.token_env,
                        clear_token=args.clear_token,
                        allow_insecure_http=args.allow_insecure_http,
                        allow_public_remote=args.allow_public_remote,
                        selection_mode=args.selection_mode,
                        fallback_enabled=args.fallback_enabled,
                        fallback_endpoint=args.fallback_endpoint,
                        as_json=as_json,
                    )
                parser.parse_args(["ollama", "remote", "--help"])
                return 0
            if args.ollama_cmd == "models":
                return run_ollama_models(mode=args.mode, as_json=as_json)
            if args.ollama_cmd == "running":
                return run_ollama_running(mode=args.mode, as_json=as_json)
            if args.ollama_cmd == "inspect":
                return run_ollama_inspect(args.model, mode=args.mode, as_json=as_json)
            if args.ollama_cmd == "pull":
                return run_ollama_pull(args.model, mode=args.mode, yes=args.yes, as_json=as_json)
            if args.ollama_cmd == "test":
                return run_ollama_test(args.model, mode=args.mode, as_json=as_json)
            if args.ollama_cmd == "chat":
                return run_ollama_chat(
                    args.model,
                    args.prompt,
                    system_prompt=args.system,
                    mode=args.mode,
                    stream=args.stream,
                    json_format=args.json_format,
                    max_tokens=args.max_tokens,
                    as_json=as_json,
                )
            if args.ollama_cmd == "embeddings":
                return run_ollama_embeddings(
                    args.model,
                    args.text,
                    mode=args.mode,
                    store_key=args.store_key,
                    as_json=as_json,
                )
            parser.parse_args(["ollama", "--help"])
            return 0
        if cmd == "agents":
            if args.agents_cmd == "list":
                return run_agents_list(as_json=as_json)
            if args.agents_cmd == "status":
                return run_agents_status(as_json=as_json)
            if args.agents_cmd == "run":
                return run_agent_execute(args.agent_id, objective=args.objective, as_json=as_json)
            if args.agents_cmd == "collaborate":
                return run_agents_collaborate(
                    args.project_id,
                    resume_collab_id=args.resume_collab_id,
                    as_json=as_json,
                )
            if args.agents_cmd == "workforce":
                return run_agents_workforce(as_json=as_json)
            parser.parse_args(["agents", "--help"])
            return 0
        if cmd == "agent":
            if args.agent_cmd == "think":
                return run_agent_think(args.agent_id, args.prompt, project_id=args.project_id, as_json=as_json)
            if args.agent_cmd == "execute":
                return run_agent_execute_task(args.agent_id, args.task_id, as_json=as_json)
            parser.parse_args(["agent", "--help"])
            return 0
        if cmd == "memory":
            if args.memory_cmd == "inspect":
                return run_memory_inspect(as_json=as_json)
            if args.memory_cmd == "search":
                return run_memory_search(args.query, limit=args.limit, as_json=as_json)
            parser.parse_args(["memory", "--help"])
            return 0
        if cmd == "echo":
            if args.echo_cmd == "status":
                return run_echo_status(as_json=as_json)
            if args.echo_cmd == "history":
                return run_echo_history(
                    project_id=args.project_id,
                    agent_id=args.agent_id,
                    limit=args.limit,
                    as_json=as_json,
                )
            if args.echo_cmd == "send":
                return run_echo_send(
                    sender=args.sender,
                    receiver=args.receiver,
                    content=args.content,
                    project_id=args.project_id,
                    as_json=as_json,
                )
            parser.parse_args(["echo", "--help"])
            return 0
        if cmd == "project":
            if args.project_cmd == "create":
                return run_project_create(args.title, objective=args.objective, as_json=as_json)
            if args.project_cmd == "list":
                return run_project_list(as_json=as_json)
            if args.project_cmd == "show":
                return run_project_show(args.project_id, as_json=as_json)
            if args.project_cmd == "run":
                return run_project_run(args.project_id, as_json=as_json)
            if args.project_cmd == "search":
                return run_project_search(
                    query=args.query,
                    tag=args.tag,
                    include_archived=not args.active_only,
                    as_json=as_json,
                )
            if args.project_cmd == "tag":
                return run_project_tag(args.project_id, args.tag, as_json=as_json)
            if args.project_cmd == "duplicate":
                return run_project_duplicate(args.project_id, title=args.title, as_json=as_json)
            if args.project_cmd == "archive":
                return run_project_archive(args.project_id, True, as_json=as_json)
            if args.project_cmd == "unarchive":
                return run_project_archive(args.project_id, False, as_json=as_json)
            if args.project_cmd == "version":
                return run_project_version(args.project_id, summary=args.summary, as_json=as_json)
            if args.project_cmd == "backup":
                return run_project_backup(args.project_id, target_rel=args.path, as_json=as_json)
            if args.project_cmd == "restore":
                return run_project_restore(args.backup_path, as_json=as_json)
            parser.parse_args(["project", "--help"])
            return 0
        if cmd == "world":
            if args.world_cmd == "status":
                return run_world_status(as_json=as_json)
            if args.world_cmd == "characters":
                return run_world_characters(as_json=as_json)
            if args.world_cmd == "export":
                return run_world_export(output_name=args.name, as_json=as_json)
            if args.world_cmd == "templates":
                return run_world_templates(as_json=as_json)
            if args.world_cmd == "export-template":
                return run_world_export_template(args.template_id, output_name=args.name, as_json=as_json)
            if args.world_cmd == "assets":
                return run_world_assets(project_id=args.project_id, as_json=as_json)
            parser.parse_args(["world", "--help"])
            return 0
        if cmd == "factory":
            if args.factory_cmd == "research":
                return run_factory_research(args.topic, as_json=as_json)
            if args.factory_cmd == "video":
                return run_factory_video(args.topic, as_json=as_json)
            if args.factory_cmd == "styles":
                return run_factory_styles(as_json=as_json)
            if args.factory_cmd == "remake":
                return run_factory_remake(args.input, style=args.style, output=args.output, crf=args.crf, as_json=as_json)
            parser.parse_args(["factory", "--help"])
            return 0
        if cmd == "director":
            if args.director_cmd in ("run", "produce"):
                return run_director_produce(
                    args.request_text,
                    project_id=args.project_id,
                    style=args.style,
                    template=args.template,
                    interrupt_after=args.interrupt_after,
                    as_json=as_json,
                )
            if args.director_cmd == "resume":
                return run_director_resume(args.run_id, interrupt_after=args.interrupt_after, as_json=as_json)
            if args.director_cmd == "list":
                return run_director_list(limit=args.limit, as_json=as_json)
            if args.director_cmd == "show":
                return run_director_show(args.run_id, as_json=as_json)
            if args.director_cmd == "modify":
                return run_director_modify(args.run_id, args.stage, args.updates_json, as_json=as_json)
            parser.parse_args(["director", "--help"])
            return 0
        if cmd == "shorts":
            if args.shorts_cmd == "generate":
                return run_shorts_generate(args.project_id, aspect=args.aspect, count=args.count, as_json=as_json)
            parser.parse_args(["shorts", "--help"])
            return 0
        if cmd == "music":
            if args.music_cmd == "compose":
                return run_music_compose(
                    args.topic,
                    project_id=args.project_id,
                    mood=args.mood,
                    duration=args.duration,
                    as_json=as_json,
                )
            if args.music_cmd == "analyze":
                return run_music_analyze(args.wav_path, as_json=as_json)
            parser.parse_args(["music", "--help"])
            return 0
        if cmd == "learn":
            if args.learn_cmd == "course":
                return run_learn_course(
                    args.topic,
                    audience=args.audience,
                    difficulty=args.difficulty,
                    language=args.lang,
                    project_id=args.project_id,
                    as_json=as_json,
                )
            if args.learn_cmd == "list":
                return run_learn_list(as_json=as_json)
            parser.parse_args(["learn", "--help"])
            return 0
        if cmd == "arch":
            if args.arch_cmd == "demo":
                return run_arch_demo(
                    name=args.name,
                    floors=args.floors,
                    unit=args.unit,
                    lighting=args.lighting,
                    active_floor=args.active_floor,
                    cutaway=args.cutaway,
                    material=args.material,
                    project_id=args.project_id,
                    as_json=as_json,
                )
            parser.parse_args(["arch", "--help"])
            return 0
        if cmd == "providers":
            if args.providers_cmd == "catalog":
                return run_providers_catalog(probe=args.probe, as_json=as_json)
            parser.parse_args(["providers", "--help"])
            return 0
        if cmd == "quality":
            if args.quality_cmd == "audit":
                return run_quality_audit(project_id=args.project_id, as_json=as_json)
            if args.quality_cmd == "repair":
                return run_quality_repair(args.project_id, as_json=as_json)
            if args.quality_cmd == "list":
                return run_quality_list(as_json=as_json)
            parser.parse_args(["quality", "--help"])
            return 0
        if cmd == "evolution":
            if args.evolution_cmd == "inspect":
                return run_evolution_inspect(as_json=as_json)
            if args.evolution_cmd == "test":
                return run_evolution_test(as_json=as_json)
            parser.parse_args(["evolution", "--help"])
            return 0

        parser.print_help()
        return 1
    except (KeyError, ValueError, SecurityViolationError, TaskValidationError, FileNotFoundError, MemoryError) as exc:
        if as_json:
            print(json.dumps({"error": str(exc)}, indent=2))
        else:
            print(f"[ERROR] {exc}", file=sys.stderr)
        return 2


def entrypoint() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    entrypoint()
