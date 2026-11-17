# Memory Architecture Protocol

ContextOS enforces strict dual-scope local-first persistence:

## 1. Global Database (`contextos/global/global.sqlite`)
- Stores cross-project preferences and verified universal knowledge.
- Tables: `global_preferences`, `global_knowledge`, `global_references`, `global_settings`, `schema_version`.
- Explicit promotion only: Project facts are never automatically dumped into global storage.

## 2. Project Database (`contextos/projects/<project-id>/project.sqlite`)
- Dedicated SQLite database per project running in WAL mode with foreign keys enabled.
- Tables:
  - `projects`, `chats`, `messages`
  - `chat_memory` (scoped short/medium term memory)
  - `project_facts` (shared source of truth across all chats in project)
  - `decisions` (architectural decisions with supersession lineage)
  - `task_checkpoints` (execution state, progress, and file checksums)
  - `task_states` (master task dependency graphs)
  - `file_index` (indexed project files)
  - `embeddings` (metadata for vector records)

## 3. Append-Only JSONL Event Archives (`projects/<project-id>/archive/<chat-id>.jsonl`)
- Contains complete, uncompressed raw conversation history.
- Every message line is validated by SHA-256 hash.

## 4. Markdown Snapshots (`projects/<project-id>/snapshots/`)
- Human-readable project states (`project_state_<timestamp>.md`) and chat states (`chat_<chat_id>_<timestamp>.md`).
