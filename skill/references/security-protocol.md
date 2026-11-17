# Security & Privacy Protocol

## 1. Local-First Isolation
- All storage operations (SQLite, FTS5, sqlite-vec) remain strictly local.
- No memory records or codebase contents are transmitted to external vector databases or third-party embedding APIs.

## 2. Project Sandboxing
- Queries and memory retrievals enforce mandatory `project_id` filters.
- Memory from `project-001` must never be exposed or retrieved by conversations belonging to `project-002`.

## 3. Data Protection & Backups
- Database backups use non-blocking SQLite `backup` API to ensure file consistency.
- Integrity verification prevents restoring corrupt database snapshots.
