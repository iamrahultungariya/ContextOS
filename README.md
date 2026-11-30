# ContextOS 2.0: Autonomous Execution, Orchestration & Zero-Friction Architecture

**Version:** 2.0.0  
**Type:** Production AI Operating Environment & Local-First Memory Infrastructure  
**Execution Architecture:** Native-First Hybrid Orchestration (Centralized Native Controller + Explicit Subagent Gateway)  
**Primary Objective:** Deliver a zero-friction, deterministic, self-discovering AI operating system featuring immutable agent communication (CACP 1.0), cryptographic durable checkpoints, and fail-closed permission gates while maintaining 100% backward compatibility with ContextOS 1.0 memory engines.

---

## Quickstart (Zero-Friction 10-Second Setup)

### 1-Liner Installation & Automatic Environment Bootstrap
```bash
pip install -e . && contextos bootstrap
```
`contextos bootstrap` automatically:
1. Detects host OS, Python runtime (3.10+), and SQLite extensions (`sqlite-vec`, `fastembed`).
2. Configures and checks SQLite WAL mode (`PRAGMA journal_mode = WAL;`).
3. Executes database migrations and bootstraps `default-project`.
4. Auto-detects and installs MCP configurations for **Claude Desktop**, **Cursor**, **Claude Code**, and **Antigravity**.
5. Emits a deterministic, cryptographically signed installation manifest (`contextos/manifest.json`).

### Unified CLI & AI Slash Commands
ContextOS 2.0 guarantees 100% syntactic and semantic equivalence between terminal CLI commands and in-chat AI slash commands:

| Capability | Terminal CLI | AI Slash Command | Description |
| :--- | :--- | :--- | :--- |
| **Status** | `contextos status` | `/ctx status` | Inspect project health, capability counts, and subagent state. |
| **Doctor** | `contextos doctor` | `/ctx doctor` | Run full diagnostic suite across runtimes and vector dependencies. |
| **Execute** | `contextos execute --request "..."` | `/ctx execute "..."` | Orchestrate task through default Native Execution Controller. |
| **Subagents** | `contextos execute --subagents` | `/subagents "..."` | **Explicitly authorize** specialist subagent dispatch for the task. |
| **Resume** | `contextos resume --id <exec-id>` | `/ctx resume <id>` | Resume interrupted execution safely from latest durable checkpoint. |
| **Search** | `contextos search --query "..."` | `/ctx search "..."` | Hybrid RRF lexical (FTS5 BM25) + dense vector search. |
| **Tools** | `contextos tools` | `/ctx tools` | List registered tools and circuit breaker states. |
| **Agents** | `contextos agents` | `/ctx agents` | List 9 machine-readable specialist agent manifests. |
| **Daemon** | `contextos daemon [start\|stop\|status]` | `/ctx daemon` | Keep ONNX fastembed model warm in memory to eliminate cold-start latency. |
| **Load-Context** | `contextos load-context` | `/ctx load-context` | Auto-load project decisions, facts, and checkpoint resume state for new chats. |
| **Budget** | `contextos budget` | `/ctx budget` | Monitor real-time token budget consumption and context window thresholds. |
| **Checkpoint** | `contextos checkpoint [--batch]` | `/ctx checkpoint` | Create atomic cryptographic durable checkpoints for staged milestones. |

---

## 1. Absolute Subagent Policy

In ContextOS 2.0, the following invariant is strictly enforced:

> **`subagents_enabled = false` by default across the entire system.**

- Subagents are **never** spawned automatically by task complexity, long-horizon mode, multi-step dependencies, or orchestrator recommendations.
- Subagent dispatch is **only authorized** by an explicit user-issued `/subagents` command or `--subagents` CLI flag.
- The authorization is strictly single-task scoped: it expires immediately upon completion and never persists silently into future tasks.
- In unsupported environments, the system raises a clear `SubagentCapabilityError` rather than fabricating or silently failing execution.

---

## 2. Target 6-Layer Architecture

```
Layer 1: AI Interaction Layer
  ├── Unified CLI Dispatcher (`contextos`) & AI Slash-Command Parser (`/ctx`, `/subagents`)
  └── Zero-Friction Bootstrap Engine & Automatic Editor Configuration Adapters
Layer 2: Intelligence Layer
  ├── Intent Analyzer, Task Complexity Classifier, Dynamic Risk Classifier
  └── Execution Planner (Automatic Quick / Deep / Long Horizon Mode Selection)
Layer 3: Orchestration Layer
  ├── Central Orchestrator & Task State Machine (PENDING → PLANNED → READY → RUNNING → COMPLETED)
  ├── Native Execution Controller (Default single-agent sequential engine)
  └── Explicit Subagent Controller (Gated strictly by user `/subagents` authorization)
Layer 4: Communication Layer (CACP 1.0)
  ├── Standard Versioned Message Envelope & Canonical JSON SHA-256 Payload Hasher
  ├── Immutable Append-Only Message Store (`contextos/messages/`)
  ├── Provenance & Trust Classifier (VERIFIED | SUPPORTED | UNVERIFIED | CONFLICTED | REJECTED)
  └── Two-Phase Acknowledgement Handler & Exponential Backoff Retry Manager
Layer 5: Execution & Security Layer
  ├── Tool Registry & In-Memory Capability Discovery (<10ms latency floor)
  ├── Fail-Closed Security Permission Engine (least privilege tool & filesystem gates)
  ├── Tool Resilience Circuit Breaker (CLOSED → OPEN → HALF_OPEN state machine)
  └── Durable Checkpoint Engine & Idempotent Side-Effect Recovery Controller
Layer 6: Context & Storage Layer (ContextOS 1.0 Preserved)
  ├── SQLite WAL Structured Storage (foreign keys, FTS5 BM25 virtual tables)
  ├── Dense Vector Indexing via `sqlite-vec` & local ONNX `fastembed` (BAAI/bge-small-en-v1.5)
  ├── Append-Only JSONL Event Archives with SHA-256 tamper-proof chaining
  └── Markdown Snapshots & Project-Isolated Truth Bases
```

---

## 3. ContextOS Agent Communication Protocol (CACP 1.0)

CACP 1.0 governs all communication between the orchestrator, specialist agents, and external systems:

### Standard Envelope Structure
```json
{
  "protocol": "CACP",
  "protocol_version": "1.0",
  "message_id": "msg-8f12a4b89c01",
  "task_id": "task-001",
  "execution_id": "exec-992a-bc12",
  "sender": "planner",
  "receiver": "developer",
  "message_type": "task_assignment",
  "created_at": "2026-11-19T06:30:00Z",
  "payload": {
    "task_id": "task-001",
    "objective": "Build authentication middleware"
  },
  "provenance": {
    "source_ids": ["spec-auth.v1"],
    "verification_status": "verified"
  },
  "integrity": {
    "algorithm": "SHA-256",
    "payload_hash": "a4f89b...3c2"
  }
}
```

### Protocol Guarantees
- **Immutability:** Original messages are never overwritten. Message corrections create new messages referencing `supersedes_message_id`.
- **Integrity:** Payloads are hashed using canonical JSON serialization (sorted keys, compact separators). Any payload alteration fails verification.
- **Acknowledgements:** Supported states: `RECEIVED`, `VALIDATED`, `REJECTED`, `PROCESSING`, and `COMPLETED`.
- **Idempotency:** Unique operation IDs and exponential backoff with jitter prevent duplicate side-effects.

---

## 4. Specialist Agent Registry & Least-Privilege Permissions

ContextOS 2.0 includes 9 machine-readable specialist manifests in `src/contextos/agents/manifests/`:

| Specialist Agent | Core Capabilities | Permissions |
| :--- | :--- | :--- |
| **`planner`** | Task decomposition, dependency analysis, mode detection | `memory_read: true`, write: false |
| **`researcher`** | Evidence collection, technical research, source comparison | `memory_read: true`, write: false |
| **`architect`** | System architecture, data modeling, API contract design | `memory_read: true`, `memory_write: true` |
| **`developer`** | Code implementation, refactoring, patch generation | `memory_read/write: true`, `filesystem_write: true` |
| **`debugger`** | Root cause analysis, stack trace diagnosis, regression pinpointing | `memory_read: true`, `filesystem_write: false` |
| **`tester`** | Test suite generation, edge case validation, test execution | `memory_read/write: true`, `filesystem_write: true` |
| **`reviewer`** | Security audit, code quality review, compliance checking | `memory_read: true`, write: false |
| **`security`** | Threat modeling, permission auditing, secret exposure prevention | `memory_read: true`, write: false |
| **`documentation`** | API docs, architecture guides, onboarding guides | `memory_read/write: true`, `filesystem_write: true` |

---

## 5. Durable Checkpoints & Safe Recovery Engine

For long-horizon tasks and interrupted executions:
- **Durable Checkpoints:** Every execution stage writes a cryptographically hashed checkpoint (`contextos/checkpoints/cp-<exec-id>-<task-id>.json`).
- **Tampering Detection:** If a checkpoint file is altered or corrupted, `verify_integrity` returns `False`, rejecting corrupted checkpoints and rolling back safely.
- **Side-Effect Reconciliation:** Resuming an interrupted execution (`contextos resume --id <exec-id>`) skips all previously validated stages and resumes execution precisely at the earliest safe continuation point (`resume_from_stage`) without repeating non-idempotent writes.

---

## 6. Performance Benchmarks & Latency Floors

ContextOS 2.0 enforces strict sub-second performance budgets verified by automated benchmarks:

| Benchmark Operation | ContextOS 2.0 Latency | Specification Ceiling | Status |
| :--- | :---: | :---: | :---: |
| **In-Memory Capability Lookup** | **0.002 ms** | < 10.0 ms | **PASS (5000x faster)** |
| **In-Memory Tool Lookup** | **0.002 ms** | < 10.0 ms | **PASS (5000x faster)** |
| **Specialist Agent Manifest Discovery** | **0.003 ms** | < 10.0 ms | **PASS (3300x faster)** |
| **CACP Canonical JSON SHA-256 Hashing** | **0.045 ms** | < 5.0 ms | **PASS (110x faster)** |
| **Zero-Friction Bootstrap Duration** | **1.21 s** | < 5.0 s | **PASS (4x faster)** |

---

## 7. Test Suite Status

ContextOS 2.0 is validated with **81 tests across 28 test suites** with 100% pass rate:
```bash
pytest -v
======================= 81 passed, 4 warnings in 28.93s =======================
```
- **ContextOS 1.0 Compatibility:** 34 tests covering SQLite WAL storage, hybrid RRF search, fastembed embeddings, MCP server, context manager, and memory integrity continue to pass without regression.
- **ContextOS 2.0 Architecture:** 47 new tests covering CACP envelopes, immutable message stores, specialist registries, explicit subagent gates, durable checkpoints, recovery controllers, security permission engines, tool circuit breakers, and end-to-end integration.

---

## 8. License

Apache License 2.0. See `LICENSE` for details.
