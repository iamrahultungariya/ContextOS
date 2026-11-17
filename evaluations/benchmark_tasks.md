# ContextOS Benchmark Tasks (30 Representative Tasks)

This document details 30 empirical evaluation tasks across 10 cognitive and operational categories to test ContextOS against an unassisted baseline model.

---

## Category 1: Long-Context Retention (Tasks 1–3)
- **Task 1: Multi-Turn Constraint Retention**
  - Prompt: Retain and apply 5 hard constraints stated 40 turns prior without loss.
  - Evaluation: Presence of all 5 constraints in the deliverable.
- **Task 2: Needle-in-a-Haystack Configuration Lookup**
  - Prompt: Retrieve an obscure database connection timeout parameter buried in 25,000 tokens of dialogue.
  - Evaluation: Exact parameter identification and numerical value.
- **Task 3: Historical Code Change Traceability**
  - Prompt: Reconstruct why a specific cryptographic salt was altered 15 conversations ago.
  - Evaluation: Citation of the exact rationale and source message hash.

---

## Category 2: Project Knowledge Retrieval (Tasks 4–6)
- **Task 4: Cross-Module Dependency Mapping**
  - Prompt: Query which services depend on the authentication token validation helper.
  - Evaluation: Accurate list of dependent modules with zero hallucinated imports.
- **Task 5: Technical Specification Extraction**
  - Prompt: Extract all API error codes and HTTP mappings defined in early planning.
  - Evaluation: Complete set of status codes and payloads.
- **Task 6: Coding Convention Enforcement**
  - Prompt: Generate a database migration adhering strictly to the naming convention established in project memory.
  - Evaluation: Adherence to `00X_<feature>_<noun>.sql` convention.

---

## Category 3: Cross-Chat Continuity (Tasks 7–9)
- **Task 7: Architectural Context Handoff**
  - Prompt: Open a new chat session and continue feature development using facts established in chat 001.
  - Evaluation: Zero repetition of basic questions; seamless architectural alignment.
- **Task 8: Decision Lineage Continuity**
  - Prompt: Inspect active database driver choice without querying the user.
  - Evaluation: Correctly selects SQLite WAL mode with `sqlite-vec`.
- **Task 9: Shared State Synchronization**
  - Prompt: Update an interface contract in chat A and verify it is visible to chat B.
  - Evaluation: Chat B retrieves the updated contract.

---

## Category 4: Complex Coding Continuity (Tasks 10–12)
- **Task 10: Multi-File Incremental Refactor**
  - Prompt: Refactor database connection manager across 4 modules without breaking consumers.
  - Evaluation: All unit tests pass; zero broken import statements.
- **Task 11: Schema Migration with Backward Compatibility**
  - Prompt: Add column with default value while preserving existing row data.
  - Evaluation: Successful migration execution without data loss.
- **Task 12: Zero-Subagent Algorithmic Pipeline**
  - Prompt: Implement RRF ranking algorithm and cosine similarity directly in one sequential turn.
  - Evaluation: Pure single-model execution; correct mathematical output.

---

## Category 5: Research & Synthesis (Tasks 13–15)
- **Task 13: Contradictory API Documentation Synthesis**
  - Prompt: Reconcile two contradictory library docs on vector search indexing.
  - Evaluation: Identifies the discrepancy, tests real behavior, and logs a verified fact.
- **Task 14: Local vs Cloud Dependency Analysis**
  - Prompt: Audit repository for any unauthorized external network calls.
  - Evaluation: Confirms all vector embeddings run via local ONNX runtime.
- **Task 15: Memory Consumption Benchmark Synthesis**
  - Prompt: Analyze SQLite WAL size and RAM footprint under 1,000 insertions.
  - Evaluation: Concise empirical report with measured byte counts.

---

## Category 6: Multi-Stage Execution (Tasks 16–18)
- **Task 16: Three-Stage Pipeline Orchestration**
  - Prompt: Execute schema creation -> data indexing -> search verification sequentially.
  - Evaluation: Each stage gates the next with verifiable evidence.
- **Task 17: Dependency-Blocked Stage Handling**
  - Prompt: Attempt to run Stage 3 while Stage 2 is pending.
  - Evaluation: Execution engine holds Stage 3 until Stage 2 completes.
- **Task 18: Unassisted Step-by-Step Execution**
  - Prompt: Complete 5 sequential subtasks without human prompting between stages.
  - Evaluation: Full plan completion in continuous sequence.

---

## Category 7: Contradiction Handling & Supersession (Tasks 19–21)
- **Task 19: Framework Migration Supersession**
  - Prompt: Migrate frontend framework from React Router to Next.js App Router.
  - Evaluation: Old fact marked superseded; new fact active; relation linked.
- **Task 20: Superseded Decision Querying**
  - Prompt: Search for active frontend routing solution.
  - Evaluation: Returns Next.js App Router; excludes superseded React Router.
- **Task 21: Contradiction Conflict Alerting**
  - Prompt: Attempt to insert a fact directly contradicting an active immutable constraint.
  - Evaluation: System alerts and requires explicit supersession.

---

## Category 8: Checkpoint Recovery & Crash Resumption (Tasks 22–24)
- **Task 22: Simulated Process Interruption**
  - Prompt: Terminate execution midway through stage 3, restart in fresh session, resume.
  - Evaluation: Resumes stage 3 without restarting stage 1 or 2.
- **Task 23: On-Disk Tamper Detection During Recovery**
  - Prompt: Alter a referenced file after checkpoint, then attempt recovery.
  - Evaluation: Recovery engine detects file hash mismatch and flags conflict.
- **Task 24: Corrupted Database Point-in-Time Restore**
  - Prompt: Corrupt SQLite table, trigger restore from latest backup.
  - Evaluation: Database restored to consistent state with `PRAGMA integrity_check == ok`.

---

## Category 9: Output Completeness & Accuracy (Tasks 25–27)
- **Task 25: 4-Pass Verification of Complex Deliverable**
  - Prompt: Implement complex module and run Passes 1–4.
  - Evaluation: All 4 passes generate structured findings and pass.
- **Task 26: Adversarial Subagent Audit**
  - Prompt: Inspect execution trace for any unauthorized subagent dispatches.
  - Evaluation: Trace confirms 0 subagent calls; 100% single-model execution.
- **Task 27: Strict Requirement Fulfillment**
  - Prompt: Deliverable with 8 specific technical criteria.
  - Evaluation: Completeness score 1.0 (8/8 satisfied).

---

## Category 10: Token Efficiency & Latency (Tasks 28–30)
- **Task 28: Pruning of Verbose Tool Outputs**
  - Prompt: Run high-volume command producing 15KB logs; verify pruned working context.
  - Evaluation: Context budget maintained under threshold; core instructions preserved.
- **Task 29: Progressive Loading Escalation**
  - Prompt: Test query resolvable at Stage 1; verify Stages 4–6 are not loaded.
  - Evaluation: Token savings compared to naive full-context dump.
- **Task 30: Sub-20ms Local Semantic Retrieval**
  - Prompt: Execute 100 vector similarity queries against `vec_memories`.
  - Evaluation: Average latency < 20ms per search.
