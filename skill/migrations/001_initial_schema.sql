-- ContextOS Initial Schema Migration (Version 1.0.0)

-- ============================================================================
-- GLOBAL DATABASE SCHEMA
-- ============================================================================

-- schema_version
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at REAL NOT NULL DEFAULT (unixepoch())
);

-- global_preferences
CREATE TABLE IF NOT EXISTS global_preferences (
    pref_id TEXT PRIMARY KEY,
    key TEXT UNIQUE NOT NULL,
    value TEXT NOT NULL,
    description TEXT,
    updated_at REAL NOT NULL DEFAULT (unixepoch())
);

-- global_knowledge
CREATE TABLE IF NOT EXISTS global_knowledge (
    knowledge_id TEXT PRIMARY KEY,
    category TEXT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    source TEXT DEFAULT 'user',
    created_at REAL NOT NULL DEFAULT (unixepoch()),
    updated_at REAL NOT NULL DEFAULT (unixepoch())
);

-- global_references
CREATE TABLE IF NOT EXISTS global_references (
    reference_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url_or_path TEXT NOT NULL,
    description TEXT,
    created_at REAL NOT NULL DEFAULT (unixepoch())
);

-- global_memory_relations
CREATE TABLE IF NOT EXISTS global_memory_relations (
    relation_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    confidence REAL DEFAULT 1.0
);

-- global_settings
CREATE TABLE IF NOT EXISTS global_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at REAL NOT NULL DEFAULT (unixepoch())
);

-- global_migrations
CREATE TABLE IF NOT EXISTS global_migrations (
    migration_id TEXT PRIMARY KEY,
    version INTEGER NOT NULL,
    name TEXT NOT NULL,
    applied_at REAL NOT NULL DEFAULT (unixepoch())
);

-- ============================================================================
-- PROJECT DATABASE SCHEMA
-- ============================================================================

-- projects
CREATE TABLE IF NOT EXISTS projects (
    project_id TEXT PRIMARY KEY,
    project_name TEXT NOT NULL,
    description TEXT,
    created_at REAL NOT NULL DEFAULT (unixepoch()),
    updated_at REAL NOT NULL DEFAULT (unixepoch()),
    status TEXT DEFAULT 'active'
);

-- chats
CREATE TABLE IF NOT EXISTS chats (
    chat_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    title TEXT DEFAULT 'Untitled Chat',
    created_at REAL NOT NULL DEFAULT (unixepoch()),
    updated_at REAL NOT NULL DEFAULT (unixepoch()),
    status TEXT DEFAULT 'active',
    summary_version INTEGER DEFAULT 1,
    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);

-- messages
CREATE TABLE IF NOT EXISTS messages (
    message_id TEXT PRIMARY KEY,
    chat_id TEXT NOT NULL,
    sequence_number INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    content_reference TEXT,
    content_hash TEXT,
    timestamp REAL NOT NULL DEFAULT (unixepoch()),
    message_type TEXT DEFAULT 'text',
    FOREIGN KEY(chat_id) REFERENCES chats(chat_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_messages_chat_seq ON messages(chat_id, sequence_number);

-- chat_memory
CREATE TABLE IF NOT EXISTS chat_memory (
    memory_id TEXT PRIMARY KEY,
    chat_id TEXT NOT NULL,
    category TEXT DEFAULT 'general',
    content TEXT NOT NULL,
    source_message_id TEXT,
    confidence REAL DEFAULT 1.0,
    importance REAL DEFAULT 0.5,
    created_at REAL NOT NULL DEFAULT (unixepoch()),
    updated_at REAL NOT NULL DEFAULT (unixepoch()),
    status TEXT DEFAULT 'active',
    FOREIGN KEY(chat_id) REFERENCES chats(chat_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_chat_memory_chat ON chat_memory(chat_id);

-- project_facts
CREATE TABLE IF NOT EXISTS project_facts (
    fact_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    category TEXT DEFAULT 'general',
    content TEXT NOT NULL,
    source_chat_id TEXT,
    source_message_id TEXT,
    source_type TEXT DEFAULT 'observed_fact',
    confidence REAL DEFAULT 1.0,
    verification_status TEXT DEFAULT 'verified',
    version INTEGER DEFAULT 1,
    created_at REAL NOT NULL DEFAULT (unixepoch()),
    updated_at REAL NOT NULL DEFAULT (unixepoch()),
    status TEXT DEFAULT 'active',
    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_project_facts_project ON project_facts(project_id);

-- decisions
CREATE TABLE IF NOT EXISTS decisions (
    decision_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    chat_id TEXT,
    decision TEXT NOT NULL,
    rationale TEXT NOT NULL,
    source_reference TEXT,
    status TEXT DEFAULT 'active',
    supersedes_decision_id TEXT,
    timestamp REAL NOT NULL DEFAULT (unixepoch()),
    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_decisions_project ON decisions(project_id);

-- task_checkpoints
CREATE TABLE IF NOT EXISTS task_checkpoints (
    checkpoint_id TEXT PRIMARY KEY,
    chat_id TEXT,
    project_id TEXT NOT NULL,
    task_id TEXT,
    stage_id TEXT,
    state_json TEXT NOT NULL,
    completed_items TEXT,
    pending_items TEXT,
    blockers TEXT,
    next_action TEXT,
    created_at REAL NOT NULL DEFAULT (unixepoch()),
    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_checkpoints_project ON task_checkpoints(project_id);

-- artifacts
CREATE TABLE IF NOT EXISTS artifacts (
    artifact_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    chat_id TEXT,
    name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    artifact_type TEXT DEFAULT 'document',
    content_hash TEXT,
    version INTEGER DEFAULT 1,
    created_at REAL NOT NULL DEFAULT (unixepoch()),
    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);

-- memory_relations
CREATE TABLE IF NOT EXISTS memory_relations (
    relation_id TEXT PRIMARY KEY,
    source_memory_id TEXT NOT NULL,
    target_memory_id TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    confidence REAL DEFAULT 1.0
);
CREATE INDEX IF NOT EXISTS idx_memory_relations_source ON memory_relations(source_memory_id);

-- embeddings
CREATE TABLE IF NOT EXISTS embeddings (
    embedding_id TEXT PRIMARY KEY,
    memory_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    dimensions INTEGER NOT NULL,
    vector_reference TEXT
);
CREATE INDEX IF NOT EXISTS idx_embeddings_memory ON embeddings(memory_id);

-- file_index
CREATE TABLE IF NOT EXISTS file_index (
    file_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    file_path TEXT NOT NULL,
    content_hash TEXT,
    last_modified REAL NOT NULL DEFAULT (unixepoch()),
    indexed_at REAL NOT NULL DEFAULT (unixepoch()),
    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_file_index_path ON file_index(project_id, file_path);

-- task_states
CREATE TABLE IF NOT EXISTS task_states (
    task_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    chat_id TEXT,
    objective TEXT NOT NULL,
    execution_mode TEXT DEFAULT 'deep',
    status TEXT DEFAULT 'ready',
    priority INTEGER DEFAULT 1,
    plan_reference TEXT,
    created_at REAL NOT NULL DEFAULT (unixepoch()),
    updated_at REAL NOT NULL DEFAULT (unixepoch()),
    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_task_states_project ON task_states(project_id);
