"""ZERO 2.0 Ecosystem CLI commands: director, shorts, music, learn, arch, providers, quality, workforce & project lifecycle."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from audio.music_studio import analyze_wav_file
from core.config import load_config
from core.orchestrator import ZeroOrchestrator
from core.permissions import resolve_confined_path, validate_identifier


def _emit(payload: dict[str, Any], as_json: bool, text_lines: list[str]) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        for line in text_lines:
            print(line)


def _resolve_outputs_dir(orchestrator: ZeroOrchestrator, project_id: str | None, auto_title: str) -> tuple[str, Path]:
    if project_id:
        proj = orchestrator.projects.get_project(project_id)
    else:
        proj = orchestrator.projects.create_project(
            title=auto_title[:120],
            objective=auto_title,
            metadata={"mode": "ecosystem_v2"},
        )
    proj_dir = resolve_confined_path(orchestrator.config.root_dir, proj.workspace_path)
    out_dir = proj_dir / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    return proj.project_id, out_dir


# ---- Agents Workforce (10 Core + 15 Specialists) ----


def run_agents_workforce(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    core_agents = orchestrator.agents.list_records()
    specialists = orchestrator.specialists.list_records()
    res_snap = orchestrator.models.resources.snapshot()
    payload = {
        "device_profile": res_snap["device_profile"],
        "profile_policy": res_snap["profile_policy"],
        "safe_concurrent_workers": res_snap["safe_concurrent_workers"],
        "core_count": len(core_agents),
        "specialist_count": len(specialists),
        "total_workforce": len(core_agents) + len(specialists),
        "core_agents": core_agents,
        "specialist_agents": specialists,
    }
    lines = [
        f"ZERO 2.0 Workforce ({payload['total_workforce']} agents: {len(core_agents)} core + {len(specialists)} specialists)",
        f"  Device Profile: {res_snap['device_profile']} ({res_snap['profile_policy']}, workers={res_snap['safe_concurrent_workers']})",
    ]
    for sp in specialists:
        lines.append(
            f"  {sp['agent_id']:<22} -> {sp['parent_agent_id']:<9} | {sp['department']:<26} | {sp['behavior_state']}"
        )
    _emit(payload, as_json, lines)
    return 0


# ---- Production Director (`zero director ...`) ----


def run_director_produce(
    request_text: str,
    *,
    project_id: str | None = None,
    style: str | None = None,
    template: str | None = None,
    interrupt_after: str | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    res = orchestrator.director.produce(
        request_text,
        project_id=project_id,
        style_override=style,
        template_override=template,
        interrupt_after_stage=interrupt_after,
    )
    lines = [
        f"Director Run {res['run_id']} [{res['status']}] (project={res['project_id']})",
        f"  Stages Completed: {len(res['stages_completed'])}/14 (last={res['current_stage']})",
    ]
    for k, v in res.get("artifacts", {}).items():
        lines.append(f"  {k}: {v}")
    _emit(res, as_json, lines)
    return 0


def run_director_resume(run_id: str, *, interrupt_after: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    res = orchestrator.director.resume_run(run_id, interrupt_after_stage=interrupt_after)
    lines = [
        f"Resumed Run {res['run_id']} -> [{res['status']}] ({len(res['stages_completed'])}/14 stages)",
    ]
    _emit(res, as_json, lines)
    return 0


def run_director_list(limit: int = 20, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    runs = orchestrator.director.list_runs(limit=limit)
    payload = {"runs": runs}
    lines = [f"Director Runs ({len(runs)}):"] + [
        f"  {r['run_id']} | {r['project_id']} | {r['status']:<12} | {len(r['stages_completed'])}/14 | {r['request_text'][:60]}"
        for r in runs
    ]
    _emit(payload, as_json, lines)
    return 0


def run_director_show(run_id: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    run = orchestrator.director.get_run(run_id)
    lines = [
        f"Director Run {run['run_id']} [{run['status']}] -> {run['project_id']}",
        f"  Completed Stages ({len(run['stages_completed'])}): {', '.join(run['stages_completed'])}",
    ]
    _emit(run, as_json, lines)
    return 0


def run_director_modify(run_id: str, stage_name: str, updates_json: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    updates = json.loads(updates_json)
    if not isinstance(updates, dict):
        raise ValueError("updates_json must decode to a JSON object.")
    run = orchestrator.director.modify_stage(run_id, stage_name, updates)
    _emit(run, as_json, [f"Updated stage '{stage_name}' in run {run_id}."])
    return 0


# ---- Shorts Autopilot 2.0 (`zero shorts ...`) ----


def run_shorts_generate(
    project_id: str,
    *,
    aspect: str | None = None,
    count: int = 4,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    proj = orchestrator.projects.get_project(project_id)
    proj_dir = resolve_confined_path(config.root_dir, proj.workspace_path)
    outputs_dir = proj_dir / "outputs"
    outputs_dir.mkdir(parents=True, exist_ok=True)

    tl_file = outputs_dir / "14_shared_timeline.json"
    scenes: list[dict[str, Any]] = []
    if tl_file.is_file():
        tl_data = json.loads(tl_file.read_text(encoding="utf-8"))
        scenes = list(tl_data.get("tracks", {}).get("scenes", []))
    if not scenes:
        scenes = [
            {"scene_id": "SCN-01", "title": "Core Hook", "narration": proj.objective[:100]},
            {"scene_id": "SCN-02", "title": "Key Insight", "narration": f"Visual breakdown of {proj.title}."},
            {"scene_id": "SCN-03", "title": "Practical Takeaway", "narration": "Verify facts and iterate cleanly."},
        ]

    wav_path = outputs_dir / "06_soundtrack_master.wav"
    res = orchestrator.shorts_autopilot.generate_shorts_pack(
        root_dir=config.root_dir,
        outputs_dir=outputs_dir,
        project_id=project_id,
        title=proj.title,
        objective=proj.objective,
        scenes=scenes,
        soundtrack_wav=(wav_path if wav_path.is_file() else None),
        aspect_override=aspect,
        count=count,
    )
    lines = [
        f"Shorts Autopilot 2.0 generated {res['variation_count']} variation(s) for {project_id} (review required: {res['human_review_required']})"
    ]
    for v in res["variations"]:
        lines.append(
            f"  {v['platform']:<16} | {v['aspect_ratio']} ({v['resolution']}) | {v['approval_status']} | {v.get('video_path') or 'no-mp4'}"
        )
    _emit(res, as_json, lines)
    return 0


# ---- Music & Audio Studio (`zero music ...`) ----


def run_music_compose(
    topic: str,
    *,
    project_id: str | None = None,
    mood: str = "educational_inspiring",
    duration: float = 12.0,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    pid, outputs_dir = _resolve_outputs_dir(orchestrator, project_id, f"Soundtrack: {topic}")
    res = orchestrator.music_studio.compose_soundtrack(
        outputs_dir=outputs_dir,
        seed_text=topic,
        mood=mood,
        duration_seconds=duration,
    )
    payload = {
        "project_id": pid,
        "mood": res["mood"],
        "bpm": res["bpm"],
        "duration_seconds": res["duration_seconds"],
        "note_count": res["note_count"],
        "midi_path": str(res["midi_file"].relative_to(config.root_dir)),
        "master_wav_path": str(res["master_wav"].relative_to(config.root_dir)),
        "stems": [str(s.relative_to(config.root_dir)) for s in res["stems"]],
        "reversible_stems": res["reversible_stems"],
        "analysis": res["analysis"],
    }
    lines = [
        f"Composed Soundtrack for {pid} | mood={payload['mood']} | bpm={payload['bpm']} | notes={payload['note_count']}",
        f"  MIDI: {payload['midi_path']}",
        f"  WAV : {payload['master_wav_path']} (peak={payload['analysis']['peak_dbfs']} dBFS, rms={payload['analysis']['rms_dbfs']} dBFS)",
    ]
    _emit(payload, as_json, lines)
    return 0


def run_music_analyze(wav_rel_path: str, as_json: bool = False) -> int:
    config = load_config()
    target = resolve_confined_path(config.root_dir, wav_rel_path)
    if not target.is_file():
        raise FileNotFoundError(f"WAV file not found: {wav_rel_path}")
    analysis = analyze_wav_file(target)
    analysis["relative_path"] = str(target.relative_to(config.root_dir))
    lines = [
        f"WAV Analysis ({analysis['relative_path']}):",
        f"  Duration: {analysis['duration_seconds']}s | Rate: {analysis['sample_rate']} Hz | Channels: {analysis['channels']}",
        f"  Peak: {analysis['peak_dbfs']} dBFS | RMS: {analysis['rms_dbfs']} dBFS | Clipping: {analysis['clipping_detected']}",
    ]
    _emit(analysis, as_json, lines)
    return 0


# ---- Educational Course Intelligence (`zero learn ...`) ----


def run_learn_course(
    topic: str,
    *,
    audience: str = "Curious adult and high-school learners",
    difficulty: str = "intermediate",
    language: str = "en",
    project_id: str | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    pid, outputs_dir = _resolve_outputs_dir(orchestrator, project_id, f"Course: {topic}")
    course = orchestrator.courses.generate_course(
        root_dir=config.root_dir,
        outputs_dir=outputs_dir,
        topic=topic,
        target_audience=audience,
        difficulty=difficulty,
        language=language,
        project_id=pid,
    )
    lines = [
        f"Course {course['course_id']} ({course['difficulty']}, lang={course['language']}) -> {course['course_title']}",
        f"  Objectives: {len(course['objectives'])} | Modules: {len(course['modules'])} | Verified Claims: {len(course['verified_claims'])}",
        f"  Curriculum JSON: {course['course_json_path']}",
    ]
    _emit(course, as_json, lines)
    return 0


def run_learn_list(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    courses = orchestrator.courses.list_courses()
    payload = {"courses": courses}
    lines = [f"Courses ({len(courses)}):"] + [
        f"  {c['course_id']} | {c['difficulty']:<12} | {c['course_title']}" for c in courses
    ]
    _emit(payload, as_json, lines)
    return 0


# ---- World Builder Templates & Visual Asset Inspector (`zero world ...`) ----


def run_world_templates(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    templates = orchestrator.world_templates.list_templates()
    payload = {"templates": templates, "count": len(templates)}
    lines = [f"3D Scene Templates ({len(templates)}):"] + [
        f"  {t['template_id']:<26} | {t['category']:<14} | props={t['props_count']} | {t['name']}"
        for t in templates
    ]
    _emit(payload, as_json, lines)
    return 0


def run_world_export_template(template_id: str, output_name: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    stem = validate_identifier((output_name or f"tpl_{template_id}").removesuffix(".gltf"), "output_name")
    filename = f"{stem}.gltf"
    config.output_dir.mkdir(parents=True, exist_ok=True)
    target = resolve_confined_path(config.output_dir, filename)
    gltf_doc, stats = orchestrator.world_templates.build_template_gltf(template_id, title=stem)
    target.write_text(json.dumps(gltf_doc, indent=2) + "\n", encoding="utf-8")
    rel_path = str(target.relative_to(config.root_dir))
    asset = orchestrator.world_templates.register_asset(
        project_id=None,
        asset_type="3d_template",
        source=f"template:{template_id}",
        fmt="glTF 2.0",
        license_name="MIT (ZERO Procedural Asset)",
        dimensions={"nodes": stats["nodes_count"], "meshes": stats["meshes_count"]},
        file_path=rel_path,
        usage={"template_id": template_id},
    )
    payload = {"exported": True, "path": rel_path, "stats": stats, "asset": asset}
    _emit(payload, as_json, [f"Exported template '{template_id}' -> {rel_path} ({stats['nodes_count']} nodes)"])
    return 0


def run_world_assets(project_id: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    assets = orchestrator.world_templates.list_assets(project_id=project_id)
    payload = {"assets": assets, "count": len(assets)}
    lines = [f"Visual Asset Inspector ({len(assets)} tracked):"] + [
        f"  {a['asset_id']} | {a['format']:<8} | {a['license']:<28} | {a['file_path']}" for a in assets
    ]
    _emit(payload, as_json, lines)
    return 0


# ---- Architecture Studio Pro (`zero arch ...`) ----


def run_arch_demo(
    *,
    name: str = "Civic Learning Pavilion",
    floors: int = 3,
    unit: str = "m",
    lighting: str = "day",
    active_floor: int | None = None,
    cutaway: bool = False,
    material: str = "travertine_stone",
    project_id: str | None = None,
    as_json: bool = False,
) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    pid, outputs_dir = _resolve_outputs_dir(orchestrator, project_id, f"Arch: {name}")
    spec = orchestrator.architecture_studio.generate_presentation(
        root_dir=config.root_dir,
        outputs_dir=outputs_dir,
        project_name=name,
        floors=floors,
        unit=unit,
        lighting_mode=lighting,
        active_floor=active_floor,
        cutaway_enabled=cutaway,
        primary_material=material,
    )
    spec["project_id"] = pid
    orchestrator.world_templates.register_asset(
        project_id=pid,
        asset_type="architecture_model",
        source=f"arch_studio:{material}",
        fmt="glTF 2.0",
        license_name="MIT (ZERO Procedural Architecture)",
        dimensions=spec["dimensions_m"],
        file_path=spec["gltf_path"],
        usage={"floors": floors, "unit": spec["unit"], "lighting": spec["lighting_mode"]},
    )
    lines = [
        f"Architecture Studio Pro [{pid}]: {spec['project_name']} ({len(spec['floors'])} floors, unit={spec['unit']}, lighting={spec['lighting_mode']})",
        f"  glTF : {spec['gltf_path']}",
        f"  HTML : {spec['presentation_html_path']}",
        f"  Spec : {spec['spec_path']}",
    ]
    _emit(spec, as_json, lines)
    return 0


# ---- Unified Open-Source Provider Ecosystem (`zero providers ...`) ----


def run_providers_catalog(probe: bool = False, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    cat = orchestrator.ecosystem_providers.catalog(probe_network=probe)
    lines = [
        f"ZERO 2.0 Ecosystem Providers ({cat['provider_count']} across {cat['category_count']} categories, ready={cat['ready_count']})"
    ]
    for p in cat["providers"]:
        lines.append(
            f"  {p['category']:<10} | {p['compatibility_status']:<20} | {p['provider_name']} | code={p['code_license']}"
        )
    _emit(cat, as_json, lines)
    return 0


# ---- Automated Quality Control & Backup-Before-Repair (`zero quality ...`) ----


def run_quality_audit(project_id: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    audit = orchestrator.quality_center.audit_system_and_projects(project_id=project_id)
    lines = [
        f"Quality Audit {audit['audit_id']} [{audit['scope']}] -> {'PASS' if audit['passed'] else 'FAIL'}"
    ]
    for chk in audit["checks"]:
        mark = "OK" if chk["ok"] else "FAIL"
        lines.append(f"  [{mark:<4}] {chk['name']:<26} | {chk['detail']}")
    _emit(audit, as_json, lines)
    return 0 if audit["passed"] else 2


def run_quality_repair(project_id: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    res = orchestrator.quality_center.repair_project_with_backup(project_id)
    lines = [
        f"Repair Complete ({res['project_id']}) | backup={res['backup_path']} | retest={'PASS' if res['retest_passed'] else 'FAIL'}"
    ]
    for rep in res["repairs_applied"]:
        lines.append(f"  Repaired: {rep['target']} ({rep['action']})")
    _emit(res, as_json, lines)
    return 0 if res["retest_passed"] else 2


def run_quality_list(as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    audits = orchestrator.quality_center.list_audits()
    payload = {"audits": audits}
    lines = [f"Quality Audits ({len(audits)}):"] + [
        f"  {a['audit_id']} | {a['scope']:<7} | {'PASS' if a['passed'] else 'FAIL'} | {a.get('project_id') or 'system'}"
        for a in audits
    ]
    _emit(payload, as_json, lines)
    return 0


# ---- Professional Project Lifecycle (`zero project ...`) ----


def run_project_search(query: str = "", tag: str | None = None, include_archived: bool = True, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    items = orchestrator.projects.search_projects(query=query, tag=tag, include_archived=include_archived)
    payload = {"projects": items, "count": len(items)}
    lines = [f"Project Search ({len(items)} matches):"] + [
        f"  {p['project_id']} | {p['status']:<11} | archived={p['archived']} | tags={','.join(p['tags']) or '-'} | {p['title']}"
        for p in items
    ]
    _emit(payload, as_json, lines)
    return 0


def run_project_tag(project_id: str, tag: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    tags = orchestrator.projects.add_tag(project_id, tag)
    _emit({"project_id": project_id, "tags": tags}, as_json, [f"Tags for {project_id}: {', '.join(tags)}"])
    return 0


def run_project_duplicate(project_id: str, title: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    dup = orchestrator.projects.duplicate_project(project_id, new_title=title)
    _emit(dup.to_dict(), as_json, [f"Duplicated {project_id} -> {dup.project_id}: {dup.title}"])
    return 0


def run_project_archive(project_id: str, archived: bool, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    res = orchestrator.projects.set_archived(project_id, archived)
    _emit(res, as_json, [f"Project {project_id} archived={archived}."])
    return 0


def run_project_version(project_id: str, summary: str = "Checkpoint snapshot", as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    ver = orchestrator.projects.save_version(project_id, summary=summary)
    _emit(ver, as_json, [f"Saved {ver['version_id']} for {project_id}: {ver['summary']}"])
    return 0


def run_project_backup(project_id: str, target_rel: str | None = None, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    res = orchestrator.projects.export_backup_bundle(project_id, target_rel_path=target_rel)
    _emit(res, as_json, [f"Exported backup bundle -> {res['backup_path']} ({res['file_count']} files)"])
    return 0


def run_project_restore(backup_rel_path: str, as_json: bool = False) -> int:
    config = load_config()
    orchestrator = ZeroOrchestrator(config)
    orchestrator.ensure_initialized()
    restored = orchestrator.projects.restore_backup_bundle(backup_rel_path)
    _emit(restored.to_dict(), as_json, [f"Restored backup -> {restored.project_id}: {restored.title}"])
    return 0
