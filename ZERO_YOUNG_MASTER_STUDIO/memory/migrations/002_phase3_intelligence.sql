-- ZERO — YOUNG MASTER STUDIO Phase 3 Intelligence Schema (Migration 002)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS models (
    model_id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    file_path TEXT NOT NULL,
    format TEXT NOT NULL DEFAULT 'gguf',
    architecture TEXT NOT NULL DEFAULT 'unknown',
    quantization TEXT NOT NULL DEFAULT 'unknown',
    context_length INTEGER NOT NULL DEFAULT 2048,
    estimated_ram_mb INTEGER NOT NULL DEFAULT 512,
    file_size_bytes INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT NOT NULL,
    loaded INTEGER NOT NULL DEFAULT 0,
    health_status TEXT NOT NULL DEFAULT 'REGISTERED',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    registered_at TEXT NOT NULL,
    last_used_at TEXT
);

CREATE TABLE IF NOT EXISTS agent_model_assignments (
    agent_id TEXT PRIMARY KEY,
    model_id TEXT NOT NULL,
    max_tokens INTEGER NOT NULL DEFAULT 512,
    temperature REAL NOT NULL DEFAULT 0.2,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (agent_id) REFERENCES agents(agent_id) ON DELETE CASCADE,
    FOREIGN KEY (model_id) REFERENCES models(model_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS conversation_memory (
    turn_id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    project_id TEXT,
    agent_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    token_estimate INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (agent_id) REFERENCES agents(agent_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_conv_session ON conversation_memory(session_id, turn_id DESC);
CREATE INDEX IF NOT EXISTS idx_conv_agent ON conversation_memory(agent_id, turn_id DESC);

CREATE TABLE IF NOT EXISTS tool_executions (
    exec_id TEXT PRIMARY KEY,
    tool_name TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    project_id TEXT,
    task_id TEXT,
    status TEXT NOT NULL,
    input_json TEXT NOT NULL,
    output_json TEXT NOT NULL,
    error_info TEXT,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    executed_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tool_exec_agent ON tool_executions(agent_id, executed_at DESC);

CREATE TABLE IF NOT EXISTS collaboration_sessions (
    collab_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    objective TEXT NOT NULL,
    participants_json TEXT NOT NULL,
    status TEXT NOT NULL,
    summary TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
