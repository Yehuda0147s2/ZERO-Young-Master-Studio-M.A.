-- ZERO v0.3.0 Dual Ollama & Multi-Provider Migration

CREATE TABLE IF NOT EXISTS provider_settings (
    setting_key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS provider_health_events (
    event_id TEXT PRIMARY KEY,
    provider_name TEXT NOT NULL,
    endpoint_mode TEXT NOT NULL,
    endpoint_url TEXT NOT NULL,
    healthy INTEGER NOT NULL,
    status_code INTEGER,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    failure_category TEXT,
    detail TEXT,
    checked_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_provider_health_checked
    ON provider_health_events(provider_name, endpoint_mode, checked_at DESC);

CREATE TABLE IF NOT EXISTS memory_embeddings (
    embedding_id TEXT PRIMARY KEY,
    scope TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    memory_key TEXT NOT NULL,
    source_text TEXT NOT NULL,
    model_name TEXT NOT NULL,
    provider_name TEXT NOT NULL,
    vector_json TEXT NOT NULL,
    dimensions INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_memory_embeddings_scope
    ON memory_embeddings(scope, owner_id, created_at DESC);

CREATE TABLE IF NOT EXISTS echo_message_meta (
    message_id TEXT PRIMARY KEY,
    correlation_id TEXT,
    workflow_id TEXT,
    stage_name TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (message_id) REFERENCES messages(message_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_echo_meta_correlation
    ON echo_message_meta(correlation_id);
