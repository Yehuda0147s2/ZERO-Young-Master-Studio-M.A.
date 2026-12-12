-- ZERO 2.0 Autonomous Creative Ecosystem Migration (Migration 004)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS specialist_agents (
    agent_id TEXT PRIMARY KEY,
    parent_agent_id TEXT NOT NULL,
    name TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL,
    department TEXT NOT NULL,
    personality TEXT NOT NULL,
    system_instructions TEXT NOT NULL,
    capabilities_json TEXT NOT NULL,
    tools_json TEXT NOT NULL,
    permissions_json TEXT NOT NULL,
    input_schema_json TEXT NOT NULL,
    output_schema_json TEXT NOT NULL,
    execution_limits_json TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    health_status TEXT NOT NULL DEFAULT 'HEALTHY',
    behavior_state TEXT NOT NULL DEFAULT 'IDLE',
    updated_at TEXT NOT NULL,
    FOREIGN KEY (parent_agent_id) REFERENCES agents(agent_id)
);

CREATE TABLE IF NOT EXISTS shared_timelines (
    timeline_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    title TEXT NOT NULL,
    objective TEXT NOT NULL,
    audience TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en',
    rtl INTEGER NOT NULL DEFAULT 0,
    duration_seconds REAL NOT NULL DEFAULT 30.0,
    tracks_json TEXT NOT NULL,
    stages_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_shared_timelines_project ON shared_timelines(project_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS director_runs (
    run_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    request_text TEXT NOT NULL,
    current_stage TEXT NOT NULL,
    stages_completed_json TEXT NOT NULL,
    stage_states_json TEXT NOT NULL,
    artifacts_json TEXT NOT NULL,
    status TEXT NOT NULL,
    error_info TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS project_versions (
    version_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    version_number INTEGER NOT NULL,
    summary TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS project_tags (
    project_id TEXT NOT NULL,
    tag TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (project_id, tag),
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS project_lifecycle (
    project_id TEXT PRIMARY KEY,
    archived INTEGER NOT NULL DEFAULT 0,
    template_name TEXT,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS asset_registry (
    asset_id TEXT PRIMARY KEY,
    project_id TEXT,
    asset_type TEXT NOT NULL,
    source TEXT NOT NULL,
    format TEXT NOT NULL,
    license TEXT NOT NULL,
    dimensions_json TEXT NOT NULL,
    file_path TEXT NOT NULL,
    usage_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_asset_registry_project ON asset_registry(project_id, asset_type);

CREATE TABLE IF NOT EXISTS course_catalog (
    course_id TEXT PRIMARY KEY,
    project_id TEXT,
    title TEXT NOT NULL,
    target_audience TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    objectives_json TEXT NOT NULL,
    modules_json TEXT NOT NULL,
    verified_claims_json TEXT NOT NULL,
    adaptive_notes_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quality_audits (
    audit_id TEXT PRIMARY KEY,
    scope TEXT NOT NULL,
    project_id TEXT,
    passed INTEGER NOT NULL,
    checks_json TEXT NOT NULL,
    repairs_json TEXT NOT NULL,
    retest_passed INTEGER,
    backup_path TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS provider_ecosystem (
    provider_id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    provider_name TEXT NOT NULL,
    runtime_requirements_json TEXT NOT NULL,
    supported_platforms_json TEXT NOT NULL,
    model_availability TEXT NOT NULL,
    code_license TEXT NOT NULL,
    weight_license TEXT NOT NULL,
    offline_capable INTEGER NOT NULL,
    network_required INTEGER NOT NULL,
    resource_requirements_json TEXT NOT NULL,
    compatibility_status TEXT NOT NULL,
    probed_at TEXT NOT NULL
);
