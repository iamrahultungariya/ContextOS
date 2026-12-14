---
name: context-os
description: Cognitive Context & Memory Orchestration System (Hybrid Local-First, Persistent Memory, Sequential Orchestration, Zero Subagents)
---

# ContextOS

## Project Memory Workflow (v2.0 developer alpha)

ContextOS is a local-first memory and execution orchestration system designed to prevent context degradation, maintain long-term project continuity, and enforce reasoning consistency during complex multi-stage tasks.

### Runtime contract
These instructions guide the host agent; they do not install an execution backend. Read the project README for implemented behavior. Record and retrieve context through explicit MCP calls. `execute` requires a host-supplied adapter; unsupported subagents fail explicitly. `resume` restores state and never claims to replay work. Verification requires supplied test and review evidence. Checksums detect corruption, not adversarial rewriting. Token counts are estimates. Do not present design protocols or historical benchmark percentages as measured guarantees.

### Non-Negotiable Operating Principles
1. **Never spawn subagents:** All stages and operations are performed sequentially by the single active agent model.
2. **Never discard original instructions:** Original user requirements and constraints are immutable.
3. **Never replace history with lossy summaries:** Conversation history is preserved in append-only JSONL files.
4. **Never confuse assumptions with verified facts:** All records maintain strict provenance classification.
5. **Never silently overwrite important decisions:** Replaced facts/decisions are marked `superseded` with lineage links.
6. **Never report successful persistence if storage operations failed:** Writes must be confirmed.

---

## 1. Execution Modes

The host can route tasks into three execution modes:
- **Quick Mode:** Minor edits, typo fixes, short questions. If unspecified, prompt the user:
  - `A. Quick response — minimal planning and faster execution.`
  - `B. Deep thinking — additional analysis, planning, and verification.`
- **Deep Mode:** Automatically selected for complex engineering, architecture, technical research, and multi-requirement implementations. Never prompt.
- **Long-Horizon Mode:** Automatically selected for large initiatives spanning multiple stages. Builds sequential task plans with checkpoints. Never prompt.

Refer to [execution-modes.md](references/execution-modes.md).

---

## 2. Memory Architecture & Scope Separation

ContextOS separates persistence into two distinct database scopes:
1. **Global Database (`global.sqlite`):** Stable cross-project user preferences and global knowledge. Explicit promotion only.
2. **Project Database (`project.sqlite`):** Dedicated per project (`projects/<project-id>/`). Stores project architecture facts, decisions, task states, message indexes, and embeddings. Completely isolated across projects.
3. **Append-Only JSONL Archive (`archive/<chat-id>.jsonl`):** Full, uncompressed message history with SHA-256 hash validation.
4. **Markdown Snapshots (`snapshots/`):** Human-readable recovery documents.

Refer to [memory-architecture.md](references/memory-architecture.md).

---

## 3. Progressive Context Escalation

When constructing working context, load information progressively:
- **Stage 1:** Current conversation.
- **Stage 2:** Chat summary and active task state.
- **Stage 3:** Project overview and verified project facts.
- **Stage 4:** Related chat retrieval via hybrid search.
- **Stage 5:** Original messages, files, and supporting evidence.
- **Stage 6:** Global memory (preferences only when relevant).

Refer to [context-management.md](references/context-management.md).

---

## 4. Hybrid Retrieval Engine

Combine lexical matching and semantic vector search using Reciprocal Rank Fusion:
- **Lexical Search (SQLite FTS5):** Exact technical terms, file paths, function symbols, error codes.
- **Semantic Search (`fastembed` + `sqlite-vec`):** Concept similarity via local ONNX model (`BAAI/bge-small-en-v1.5`, 384 dims).
- **Ranking:** $RRF(d) = \sum_{m} \frac{w_m}{60 + \text{rank}_m(d)} \times \text{confidence}$.

Refer to [retrieval-protocol.md](references/retrieval-protocol.md).

---

## 5. Checkpoints, Recovery & 4-Pass Verification

- Long tasks checkpoint progress, completed items, pending items, and referenced file hashes.
- If interrupted, restore checkpoint state, inspect file conflicts, and let the host reconcile side effects before continuing.
- Every deliverable must pass 4 verification passes:
  1. **Pass 1: Completeness** (All requirements satisfied)
  2. **Pass 2: Accuracy** (Test execution verified)
  3. **Pass 3: Consistency** (No architectural contradictions)
  4. **Pass 4: Adversarial Review** (Edge cases & subagent prohibition audited)

Refer to:
- [checkpoint-recovery.md](references/checkpoint-recovery.md)
- [verification-engine.md](references/verification-engine.md)
- [sequential-execution.md](references/sequential-execution.md)
- [memory-integrity.md](references/memory-integrity.md)
- [security-protocol.md](references/security-protocol.md)
