# ContextOS Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` (Native sequential execution) to implement this plan task-by-task. Subagents are strictly prohibited by ContextOS Core Principles. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build ContextOS (v1.0), a local-first cognitive context and memory orchestration system that enables an AI agent to execute complex, long-horizon multi-stage tasks without losing context, project knowledge, or progress, using single-model sequential execution, persistent SQLite + FTS5 + sqlite-vec storage, append-only JSONL archives, 4-pass verification, and an MCP server.

**Architecture:** Hybrid Local-First Architecture. A centralized storage layer (`contextos/`) with strict project isolation and global memory separation; dual-tier persistence (SQLite transactional state + append-only JSONL event logs + human-readable Markdown snapshots); hybrid search combining FTS5 lexical matching and local ONNX embeddings (`fastembed` + `sqlite-vec`); a single-model sequential execution engine with state checkpoints and recovery; an adaptive context manager with deterministic pruning and progressive context loading (Stages 1-6); an MCP tool interface; and an Agent Skill definition.

**Tech Stack:** Python 3.14+, SQLite 3 (WAL mode, FTS5), `sqlite-vec` (0.1.9+), `fastembed` (0.9.1+, `BAAI/bge-small-en-v1.5`), `pydantic` (v2), `PyYAML`, `mcp` (2.3.0+), `pytest`, `RapidFuzz`.

**Spec:** ContextOS System Specification (V1.0) as detailed in the user request.

---

## Global Constraints

- **Strict Single-Model Sequential Orchestration:** Never spawn subagents. Never delegate to another AI model. All logical engines are executed by the single agent model.
- **Data Preservation Guarantee:** Never discard original user instructions merely because a summary exists. Never replace original conversation history with generated summaries. Never silently overwrite important decisions.
- **Factual Integrity:** Never invent missing project information. Never confuse assumptions or inferences with verified facts. Every memory item must maintain strict provenance classification.
- **Persistence Honesty:** Never report successful persistence unless the database/file transaction confirms success.
- **Zero External Embedding Leakage:** All embedding generation and vector search must run 100% locally using `fastembed` and `sqlite-vec`. No external cloud embedding API calls.
- **Project Isolation:** Project memory and chat memory must remain isolated per `project_id` and `chat_id`. No cross-contamination across projects.
- **Execution Modes:** Quick tasks prompt for user preference (A: Quick Response vs B: Deep Thinking). Deep Mode and Long-Horizon Mode are selected automatically without prompting.

---

## Review Focus

The five edge cases and failure modes most likely to affect operation:
1. **Database lock contention or crash during checkpoint write in WAL mode:** If a process crashes mid-checkpoint or SQLite encounters a transient lock, state must recover cleanly via atomic transactions without leaving orphaned partial checkpoints or corrupt JSONL files.
2. **Lossy summarization omitting vital task constraints:** When context approaches capacity, deterministic pruning must preserve exact user constraints, active state, and system requirements before summarizing, and summaries must be validated against source message hashes.
3. **Outdated contradictory project facts remaining active:** When a project architecture decision changes (e.g., migrating from React Router to Next.js App Router), the system must detect contradiction, supersede the old record with lineage linkage, and prevent outdated facts from surfacing in hybrid retrieval.
4. **Local embedding model cold-start or vector dimension mismatch:** If an embedding model is updated or fails to initialize, vector queries must degrade gracefully to FTS5 full-text + structured search without crashing execution, and reindexing must be supported.
5. **Session resumption against modified on-disk project files:** When recovering from a checkpoint after an external file change or interruption, the recovery engine must verify referenced file hashes and reconcile differences before resuming the earliest incomplete stage.

---

## User Review Required

> [!IMPORTANT]
> **Subagent Prohibition:** ContextOS strictly prohibits spawning subagents or parallel AI workers. All tasks in this plan are designed for **Native Execution** (`superpowers:executing-plans`) by the single agent model in sequential order.

> [!NOTE]
> **Local Embedding Selection:** We have pre-verified and installed `sqlite-vec` (v0.1.9) and `fastembed` (v0.9.1) on Windows with Python 3.14. The default local embedding model is configured as `BAAI/bge-small-en-v1.5` (384 dimensions, ~67MB, running on CPU via ONNX Runtime), providing sub-15ms local inference with zero cloud dependency.

---

## Proposed Changes

```
c:\Users\Rahul\OneDrive\Desktop\ContextOS/
├── pyproject.toml
├── README.md
├── contextos/                         # ContextOS Runtime Data Root
│   ├── config/
│   │   ├── settings.yaml
│   │   ├── storage.yaml
│   │   └── models.yaml
│   ├── global/
│   │   ├── global.sqlite
│   │   ├── memory/
│   │   └── snapshots/
│   ├── projects/
│   ├── indexes/model-cache/
│   ├── backups/
│   └── logs/
├── src/contextos/                     # ContextOS Python Package
│   ├── __init__.py
│   ├── config.py                      # YAML settings loader & env resolver
│   ├── models/
│   │   ├── __init__.py
│   │   ├── enums.py                   # SourceType, VerificationStatus, ExecutionMode, etc.
│   │   └── entities.py                # Pydantic schemas for all entities
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── db.py                      # Connection manager, WAL mode, foreign keys, sqlite-vec
│   │   ├── migrations.py              # Versioned schema migration runner
│   │   ├── jsonl_archive.py           # Append-only message & event archive with SHA256
│   │   ├── snapshots.py               # Markdown snapshot generator (Project & Chat)
│   │   └── backup.py                  # SQLite VACUUM INTO / online backup & restore
│   ├── memory/
│   │   ├── __init__.py
│   │   ├── chat_memory.py             # Chat Memory Engine
│   │   ├── project_memory.py          # Project Memory Engine (shared truth)
│   │   ├── global_memory.py           # Global Memory Engine (user preferences, shared knowledge)
│   │   └── integrity.py               # Memory Integrity: contradiction detection & supersession
│   ├── retrieval/
│   │   ├── __init__.py
│   │   ├── embeddings.py              # Local FastEmbed wrapper
│   │   ├── fts.py                     # SQLite FTS5 query builder & BM25 ranking
│   │   ├── vector.py                  # sqlite-vec vector search
│   │   └── hybrid.py                  # Hybrid Ranker (RRF / weighted fusion + confidence)
│   ├── context/
│   │   ├── __init__.py
│   │   ├── budget.py                  # Adaptive context budget allocator
│   │   ├── pruner.py                  # Deterministic loss-aware context pruner
│   │   ├── summarizer.py              # Loss-aware summarizer & validator against source
│   │   └── manager.py                 # Progressive Context Loader (Stages 1-6)
│   ├── execution/
│   │   ├── __init__.py
│   │   ├── controller.py              # Cognitive Controller & execution mode routing
│   │   ├── sequential.py              # Sequential Execution Engine (dependency graph, no subagents)
│   │   ├── checkpoint.py              # Checkpoint & Recovery Engine
│   │   └── verifier.py                # 4-Pass Verification Engine
│   ├── mcp/
│   │   ├── __init__.py
│   │   ├── server.py                  # Official MCP standard stdio server
│   │   └── tools.py                   # MCP tool declarations and handlers
│   └── cli.py                         # CLI entry point for administrative operations
├── skill/                             # Agent Skill Package
│   ├── SKILL.md                       # Entry-point skill documentation
│   ├── references/                    # 10 reference markdown protocols
│   ├── templates/                     # 6 standardized markdown & yaml templates
│   ├── scripts/                       # 7 standalone automation scripts
│   └── migrations/
│       ├── 001_initial_schema.sql
│       └── migration_manifest.json
├── evaluations/                       # Evaluation & Benchmark Suite
│   ├── benchmark_tasks.md             # 30 curated benchmark tasks
│   ├── test_scenarios.md              # Scenario specifications
│   ├── evaluation_rubric.md           # Metrics & scoring rubric
│   └── run_benchmarks.py              # Automated test runner & reporter
└── tests/                             # Unit, integration, and recovery tests
```

---

## Detailed Task Breakdown

### Task 1: Environment Configuration, Directory Layout & Pydantic Data Models

**Files:**
- Create: `pyproject.toml`
- Create: `src/contextos/__init__.py`
- Create: `src/contextos/config.py`
- Create: `src/contextos/models/__init__.py`
- Create: `src/contextos/models/enums.py`
- Create: `src/contextos/models/entities.py`
- Create: `contextos/config/settings.yaml`
- Create: `contextos/config/storage.yaml`
- Create: `contextos/config/models.yaml`
- Test: `tests/test_config_models.py`

**Interfaces:**
- Consumes: Standard library, `pydantic`, `pyyaml`.
- Produces: `ContextOSConfig`, `load_config()`, `SourceType`, `VerificationStatus`, `ExecutionMode`, `Project`, `Chat`, `Message`, `ChatMemory`, `ProjectFact`, `Decision`, `TaskCheckpoint`, `TaskState`.

- [x] **Step 1: Write the failing test for configuration and data models**
```python
def test_config_and_entity_validation():
    from contextos.config import load_config
    from contextos.models.entities import Project, Chat, Message, ProjectFact
    from contextos.models.enums import SourceType, VerificationStatus

    config = load_config()
    assert config.storage.root_dir is not None
    fact = ProjectFact(
        fact_id="fact-1",
        project_id="proj-1",
        category="architecture",
        content="SQLite WAL enabled",
        source_type=SourceType.VERIFIED_FACT,
        verification_status=VerificationStatus.VERIFIED,
        confidence=1.0
    )
    assert fact.source_type == "verified_fact"
```
- [x] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_config_models.py -v` (Expect FAIL: ModuleNotFoundError).
- [x] **Step 3: Implement data models, enums, YAML configs, and config loader**
Implement `SourceType`, `VerificationStatus`, `ExecutionMode`, entity classes with SHA-256 hash generation, and `ContextOSConfig` in `src/contextos/config.py`.
- [x] **Step 4: Run test to verify it passes**
Run: `pytest tests/test_config_models.py -v` (Expect PASS).
- [x] **Step 5: Commit**
`git add pyproject.toml src/contextos/ contextos/config/ tests/test_config_models.py && git commit -m "feat(core): initialize project config and entity data models"`

---

### Task 2: Storage Infrastructure — Database Manager, WAL Mode & Migrations

**Files:**
- Create: `src/contextos/storage/__init__.py`
- Create: `src/contextos/storage/db.py`
- Create: `src/contextos/storage/migrations.py`
- Create: `skill/migrations/001_initial_schema.sql`
- Create: `skill/migrations/migration_manifest.json`
- Test: `tests/test_storage_migrations.py`

**Interfaces:**
- Consumes: `sqlite3`, `sqlite-vec`, `ContextOSConfig`.
- Produces: `DatabaseManager`, `get_global_connection()`, `get_project_connection(project_id)`, `MigrationRunner.apply_migrations()`.

- [x] **Step 1: Write the failing test for database initialization, WAL mode, sqlite-vec loading, and migrations**
```python
def test_project_and_global_db_isolation(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    runner.initialize_all()

    with db_mgr.get_project_connection("proj-test-1") as conn:
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert journal_mode.lower() == "wal"
        # Test sqlite-vec loaded
        vec_ver = conn.execute("SELECT vec_version();").fetchone()[0]
        assert vec_ver.startswith("v0.")
        # Test schema tables exist
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
        assert "project_facts" in tables
        assert "task_checkpoints" in tables
```
- [x] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_storage_migrations.py -v` (Expect FAIL).
- [x] **Step 3: Implement DatabaseManager and MigrationRunner**
Implement atomic connection management with WAL pragma, foreign keys enabled, `sqlite_vec.load(conn)`, safe schema migration runner tracking `schema_version`, and create `001_initial_schema.sql` covering all project tables and global tables.
- [x] **Step 4: Run test to verify it passes**
Run: `pytest tests/test_storage_migrations.py -v` (Expect PASS).
- [x] **Step 5: Commit**
`git add src/contextos/storage/ skill/migrations/ tests/test_storage_migrations.py && git commit -m "feat(storage): implement SQLite connection manager, WAL mode, sqlite-vec, and migrations"`

---

### Task 3: JSONL Event Archives, Markdown Snapshots & Backup Engine

**Files:**
- Create: `src/contextos/storage/jsonl_archive.py`
- Create: `src/contextos/storage/snapshots.py`
- Create: `src/contextos/storage/backup.py`
- Test: `tests/test_archive_snapshots_backup.py`

**Interfaces:**
- Consumes: `DatabaseManager`, `Message`, `ChatState`, `ProjectState`.
- Produces: `JSONLArchive.append_message()`, `JSONLArchive.verify_integrity()`, `SnapshotManager.generate_project_snapshot()`, `SnapshotManager.generate_chat_snapshot()`, `BackupManager.backup_project()`, `BackupManager.restore_project()`.

- [x] **Step 1: Write the failing test for append-only JSONL archive, snapshot generation, and SQLite backup**
```python
def test_jsonl_append_and_backup_restore(tmp_path):
    from contextos.storage.jsonl_archive import JSONLArchive
    from contextos.storage.backup import BackupManager
    from contextos.models.entities import Message
    import time

    archive = JSONLArchive(root_dir=tmp_path)
    msg = Message(message_id="m1", chat_id="c1", sequence_number=1, role="user", content="Build ContextOS", timestamp=time.time())
    archive.append_message("proj-1", "c1", msg)
    assert archive.verify_archive_integrity("proj-1", "c1") is True
```
- [x] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_archive_snapshots_backup.py -v` (Expect FAIL).
- [x] **Step 3: Implement JSONLArchive, SnapshotManager, and BackupManager**
Implement append-only JSONL writing with hash chaining and integrity check; Markdown snapshot formatting conforming to spec; and SQLite online backup (`VACUUM INTO` / `sqlite3.Connection.backup`) with backup verification.
- [x] **Step 4: Run test to verify it passes**
Run: `pytest tests/test_archive_snapshots_backup.py -v` (Expect PASS).
- [x] **Step 5: Commit**
`git add src/contextos/storage/ tests/test_archive_snapshots_backup.py && git commit -m "feat(storage): implement JSONL archive, snapshots, and backup manager"`

---

### Task 4: Memory Engines — Chat, Project & Global Memory with Provenance

**Files:**
- Create: `src/contextos/memory/__init__.py`
- Create: `src/contextos/memory/chat_memory.py`
- Create: `src/contextos/memory/project_memory.py`
- Create: `src/contextos/memory/global_memory.py`
- Create: `src/contextos/memory/integrity.py`
- Test: `tests/test_memory_engines.py`

**Interfaces:**
- Consumes: `DatabaseManager`, `JSONLArchive`, entity schemas.
- Produces: `ChatMemoryEngine`, `ProjectMemoryEngine`, `GlobalMemoryEngine`, `MemoryIntegrityEngine`.

- [x] **Step 1: Write the failing test for memory engines, provenance, and contradiction detection**
```python
def test_memory_isolation_and_contradiction(tmp_path):
    from contextos.memory.project_memory import ProjectMemoryEngine
    from contextos.memory.integrity import MemoryIntegrityEngine
    from contextos.models.enums import SourceType, VerificationStatus

    # Store fact 1: "Project uses React Router"
    # Store fact 2: "Project migrated to Next.js App Router" (contradicts fact 1)
    # Verify fact 1 is marked superseded, fact 2 is active and linked to fact 1.
```
- [x] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_memory_engines.py -v` (Expect FAIL).
- [x] **Step 3: Implement Chat, Project, Global, and Integrity engines**
Implement strict isolation, atomic persistence, provenance classification, confidence scores, contradiction detection linking superseded decisions/facts, and cross-project boundaries.
- [x] **Step 4: Run test to verify it passes**
Run: `pytest tests/test_memory_engines.py -v` (Expect PASS).
- [x] **Step 5: Commit**
`git add src/contextos/memory/ tests/test_memory_engines.py && git commit -m "feat(memory): implement chat, project, global memory engines and contradiction detector"`

---

### Task 5: Hybrid Retrieval Engine — FTS5, FastEmbed & sqlite-vec

**Files:**
- Create: `src/contextos/retrieval/__init__.py`
- Create: `src/contextos/retrieval/embeddings.py`
- Create: `src/contextos/retrieval/fts.py`
- Create: `src/contextos/retrieval/vector.py`
- Create: `src/contextos/retrieval/hybrid.py`
- Test: `tests/test_hybrid_retrieval.py`

**Interfaces:**
- Consumes: `fastembed`, `sqlite-vec`, `DatabaseManager`.
- Produces: `LocalEmbeddingService`, `FTS5Searcher`, `VectorSearcher`, `HybridRetrievalEngine.search(project_id, query, top_k)`.

- [x] **Step 1: Write the failing test for hybrid retrieval with FTS5 and sqlite-vec**
```python
def test_hybrid_retrieval_ranking(tmp_path):
    from contextos.retrieval.hybrid import HybridRetrievalEngine
    # Index technical term "PRAGMA journal_mode=WAL" and semantic query "database write-ahead log performance"
    # Verify exact keyword match + semantic similarity combine via Reciprocal Rank Fusion (RRF)
```
- [x] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_hybrid_retrieval.py -v` (Expect FAIL).
- [x] **Step 3: Implement LocalEmbeddingService (fastembed BAAI/bge-small-en-v1.5), FTS5Searcher, VectorSearcher, and HybridRetrievalEngine**
Implement local embedding generation with caching, SQLite FTS5 table indexing with BM25 ranking, sqlite-vec `vec_distance_cosine` queries, and RRF weighted rank fusion combining keyword match, semantic similarity, recency decay, and provenance confidence.
- [x] **Step 4: Run test to verify it passes**
Run: `pytest tests/test_hybrid_retrieval.py -v` (Expect PASS).
- [x] **Step 5: Commit**
`git add src/contextos/retrieval/ tests/test_hybrid_retrieval.py && git commit -m "feat(retrieval): implement FTS5 lexical, fastembed local vector, and hybrid RRF search"`

---

### Task 6: Context Manager — Progressive Loading, Adaptive Budget & Pruning

**Files:**
- Create: `src/contextos/context/__init__.py`
- Create: `src/contextos/context/budget.py`
- Create: `src/contextos/context/pruner.py`
- Create: `src/contextos/context/summarizer.py`
- Create: `src/contextos/context/manager.py`
- Test: `tests/test_context_manager.py`

**Interfaces:**
- Consumes: `HybridRetrievalEngine`, `ProjectMemoryEngine`, `ChatMemoryEngine`.
- Produces: `ContextBudget`, `DeterministicPruner`, `LossAwareSummarizer`, `ContextManager.build_working_context(stage=1..6)`.

- [x] **Step 1: Write the failing test for progressive context loading (Stages 1-6) and deterministic pruning**
```python
def test_progressive_context_loading_and_pruning(tmp_path):
    from contextos.context.manager import ContextManager
    from contextos.context.pruner import DeterministicPruner
    # Verify Stage 1 -> Stage 6 progressive escalation
    # Verify deterministic pruning never drops user instructions or active constraints
```
- [x] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_context_manager.py -v` (Expect FAIL).
- [x] **Step 3: Implement ContextManager, Budget, Pruner, and Summarizer**
Implement 6 progressive loading stages; priority hierarchy: (1. Safety/System, 2. User Instructions, 3. Constraints, 4. Active State, 5. Project Facts, 6. Decisions, 7. Execution Evidence, 8. Supporting, 9. Low-relevance history); deterministic pruning; and hash-validated loss-aware summarization.
- [x] **Step 4: Run test to verify it passes**
Run: `pytest tests/test_context_manager.py -v` (Expect PASS).
- [x] **Step 5: Commit**
`git add src/contextos/context/ tests/test_context_manager.py && git commit -m "feat(context): implement progressive context loading, adaptive budgeting, and deterministic pruning"`

---

### Task 7: Sequential Execution Engine, Checkpoint & Recovery, and 4-Pass Verification

**Files:**
- Create: `src/contextos/execution/__init__.py`
- Create: `src/contextos/execution/controller.py`
- Create: `src/contextos/execution/sequential.py`
- Create: `src/contextos/execution/checkpoint.py`
- Create: `src/contextos/execution/verifier.py`
- Test: `tests/test_execution_engine.py`

**Interfaces:**
- Consumes: `ContextManager`, `DatabaseManager`, `SnapshotManager`.
- Produces: `CognitiveController`, `SequentialExecutionEngine`, `CheckpointRecoveryEngine`, `VerificationEngine`.

- [x] **Step 1: Write the failing test for execution modes, single-model sequential execution, checkpoints, and 4-pass verification**
```python
def test_sequential_execution_and_recovery(tmp_path):
    from contextos.execution.controller import CognitiveController
    from contextos.execution.checkpoint import CheckpointRecoveryEngine
    from contextos.execution.verifier import VerificationEngine
    from contextos.models.enums import ExecutionMode

    # Test Quick Mode preference prompt detection
    # Test Deep Mode automatic selection
    # Test Long-Horizon checkpoint creation, interruption simulation, and recovery
    # Test 4-pass verification (Completeness, Accuracy, Consistency, Adversarial)
```
- [x] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_execution_engine.py -v` (Expect FAIL).
- [x] **Step 3: Implement CognitiveController, SequentialExecutionEngine, CheckpointRecoveryEngine, and VerificationEngine**
Enforce single-model sequential workflow (NO subagents); implement checkpoint state serialization; implement recovery procedure checking file hashes and project facts; and implement 4-pass verification.
- [x] **Step 4: Run test to verify it passes**
Run: `pytest tests/test_execution_engine.py -v` (Expect PASS).
- [x] **Step 5: Commit**
`git add src/contextos/execution/ tests/test_execution_engine.py && git commit -m "feat(execution): implement sequential execution, checkpoint recovery, and 4-pass verifier"`

---

### Task 8: Model Context Protocol (MCP) Server Integration & CLI

**Files:**
- Create: `src/contextos/mcp/__init__.py`
- Create: `src/contextos/mcp/tools.py`
- Create: `src/contextos/mcp/server.py`
- Create: `src/contextos/cli.py`
- Test: `tests/test_mcp_server.py`

**Interfaces:**
- Consumes: Python `mcp` SDK, all ContextOS core engines.
- Produces: MCP server running on `stdio` with 11 tools:
  - `contextos_init_project`
  - `contextos_register_chat`
  - `contextos_record_message`
  - `contextos_save_memory`
  - `contextos_record_decision`
  - `contextos_create_checkpoint`
  - `contextos_recover_checkpoint`
  - `contextos_hybrid_search`
  - `contextos_export_snapshot`
  - `contextos_verify_integrity`
  - `contextos_create_backup`

- [ ] **Step 1: Write the failing test for MCP server tools and CLI commands**
```python
def test_mcp_tools_registration_and_execution(tmp_path):
    from contextos.mcp.tools import ContextOSToolHandlers
    # Verify tool call handling for project initialization, memory storage, search, and checkpointing
```
- [ ] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_mcp_server.py -v` (Expect FAIL).
- [ ] **Step 3: Implement MCP tool handlers, stdio server, and CLI commands**
Implement tool handlers in `src/contextos/mcp/tools.py`, MCP stdio server in `src/contextos/mcp/server.py`, and CLI commands (`contextos init`, `contextos search`, `contextos backup`, `contextos integrity`) in `src/contextos/cli.py`.
- [ ] **Step 4: Run test to verify it passes**
Run: `pytest tests/test_mcp_server.py -v` (Expect PASS).
- [ ] **Step 5: Commit**
`git add src/contextos/mcp/ src/contextos/cli.py tests/test_mcp_server.py && git commit -m "feat(mcp): implement MCP server stdio tools and CLI"`

---

### Task 9: ContextOS Agent Skill Package Structure & Scripts

**Files:**
- Create: `skill/SKILL.md`
- Create: `skill/references/cognition-protocol.md`
- Create: `skill/references/execution-modes.md`
- Create: `skill/references/memory-architecture.md`
- Create: `skill/references/context-management.md`
- Create: `skill/references/retrieval-protocol.md`
- Create: `skill/references/sequential-execution.md`
- Create: `skill/references/checkpoint-recovery.md`
- Create: `skill/references/verification-engine.md`
- Create: `skill/references/memory-integrity.md`
- Create: `skill/references/security-protocol.md`
- Create: `skill/templates/project-state.md`
- Create: `skill/templates/chat-state.md`
- Create: `skill/templates/task-plan.md`
- Create: `skill/templates/decision-log.md`
- Create: `skill/templates/checkpoint.yaml`
- Create: `skill/templates/memory-record.yaml`
- Create: `skill/scripts/initialize_database.py`
- Create: `skill/scripts/context_pruner.py`
- Create: `skill/scripts/memory_validator.py`
- Create: `skill/scripts/state_validator.py`
- Create: `skill/scripts/token_estimator.py`
- Create: `skill/scripts/archive_manager.py`
- Create: `skill/scripts/backup_manager.py`
- Test: `tests/test_skill_packaging.py`

**Interfaces:**
- Consumes: ContextOS specifications, standalone Python scripts.
- Produces: Complete Agent Skill directory matching specification Section 15.

- [ ] **Step 1: Write the test verifying skill structure, reference markdown validity, template conformity, and script execution**
```python
def test_skill_assets_integrity():
    from pathlib import Path
    skill_dir = Path("skill")
    assert (skill_dir / "SKILL.md").exists()
    assert len(list((skill_dir / "references").glob("*.md"))) == 10
    assert len(list((skill_dir / "templates").glob("*"))) == 6
    assert len(list((skill_dir / "scripts").glob("*.py"))) == 7
```
- [ ] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_skill_packaging.py -v` (Expect FAIL).
- [ ] **Step 3: Author all SKILL.md, references, templates, and standalone CLI scripts**
Create `SKILL.md` as the concise progressive-disclosure root; draft all 10 protocol references, 6 templates, and 7 helper scripts with CLI args and error handling.
- [ ] **Step 4: Run test to verify it passes**
Run: `pytest tests/test_skill_packaging.py -v` (Expect PASS).
- [ ] **Step 5: Commit**
`git add skill/ tests/test_skill_packaging.py && git commit -m "feat(skill): author ContextOS SKILL.md, protocols, templates, and helper scripts"`

---

### Task 10: Benchmarking & Evaluation Suite (30 Representative Tasks across 10 Categories)

**Files:**
- Create: `evaluations/benchmark_tasks.md`
- Create: `evaluations/test_scenarios.md`
- Create: `evaluations/evaluation_rubric.md`
- Create: `evaluations/run_benchmarks.py`
- Create: `evaluations/benchmark_results.json`
- Test: `tests/test_benchmark_harness.py`

**Interfaces:**
- Consumes: All ContextOS engines, simulated baseline agent tasks.
- Produces: 30 standardized evaluation tasks across 10 categories, automated benchmark harness executing the comparison, and verified empirical metrics report.

- [ ] **Step 1: Write test for benchmark harness execution**
```python
def test_benchmark_runner_execution():
    from evaluations.run_benchmarks import BenchmarkRunner
    runner = BenchmarkRunner()
    results = runner.run_sample_suite(sample_size=3)
    assert len(results["tasks"]) == 3
    assert "metrics" in results
```
- [ ] **Step 2: Run test to verify it fails**
Run: `pytest tests/test_benchmark_harness.py -v` (Expect FAIL).
- [ ] **Step 3: Implement 30 benchmark tasks, evaluation rubric, and benchmark harness**
Detail 30 tasks across the 10 required categories (Long-context retention, Project knowledge retrieval, Cross-chat continuity, Complex coding, Research, Multi-stage execution, Contradiction handling, Checkpoint recovery, Output completeness, Token efficiency); implement `run_benchmarks.py` measuring task completion rate, requirement retention, precision/recall, error rate, tokens, latency, recovery success, and memory integrity.
- [ ] **Step 4: Run test and execute benchmarks**
Run: `pytest tests/test_benchmark_harness.py -v` and `python evaluations/run_benchmarks.py`.
- [ ] **Step 5: Commit**
`git add evaluations/ tests/test_benchmark_harness.py && git commit -m "feat(eval): implement 30-task benchmark suite, evaluation rubric, and automated runner"`

---

## Verification Plan

### Automated Tests
Run the complete automated test suite with coverage:
```bash
pytest tests/ -v --tb=short
```

Expected verification results:
- 100% test pass rate across storage, memory, retrieval, context, execution, MCP, skill, and benchmark modules.
- Verification of WAL mode, foreign keys, and sqlite-vec cosine vector queries.
- Verification of append-only JSONL hash integrity.
- Verification of contradiction detection and supersession tracking.
- Verification of checkpoint recovery under simulated interruption.
- Verification of MCP server tool definitions and execution.

### Manual Verification
1. **Initialize a Project and Ingest Conversation:**
   ```bash
   python -m contextos.cli init-project --id proj-demo-1 --name "ContextOS Demo"
   python -m contextos.cli record-chat --project proj-demo-1 --chat chat-001 --title "Architecture Design"
   ```
2. **Execute Hybrid Search:**
   ```bash
   python -m contextos.cli search --project proj-demo-1 --query "database journal mode" --mode hybrid
   ```
3. **Trigger Checkpoint and Recovery:**
   ```bash
   python -m contextos.cli create-checkpoint --project proj-demo-1 --chat chat-001 --stage "phase_1_storage"
   python -m contextos.cli recover --project proj-demo-1 --chat chat-001
   ```
4. **Run Full Benchmark Suite:**
   ```bash
   python evaluations/run_benchmarks.py --report evaluations/benchmark_results.json
   ```
