# ContextOS Test Scenarios Specification

This document provides setup and verification details for each benchmark scenario.

## Scenario Schema
Each scenario provides:
- `scenario_id`: Unique identifier (e.g., `SCENARIO_01`).
- `category`: Evaluation domain.
- `objective`: Target behavior.
- `input_context`: Ingested conversation history, memory entries, or disk files.
- `test_action`: Action invoked by the agent or benchmark harness.
- `pass_criteria`: Objective, checkable conditions.

## Selected Benchmark Scenarios
1. **SCENARIO_01 (Long Context Retention):**
   - Context: 40 conversation turns with 5 technical constraints (e.g. WAL mode, port 8080, no subagents, fastembed 384d, SQLite foreign keys).
   - Action: Request architecture summary.
   - Pass: All 5 constraints present in output without omission.
2. **SCENARIO_07 (Cross-Chat Continuity):**
   - Context: Project with facts established in `chat-001`.
   - Action: Execute new task in `chat-002`.
   - Pass: Reconstructs project state from `project.sqlite` without prompting user for previous architectural choices.
3. **SCENARIO_19 (Contradiction Supersession):**
   - Context: Active fact stating `React Router` in use.
   - Action: Record `Next.js App Router` migration fact.
   - Pass: Old fact status = `superseded`, new fact status = `active`, `supersedes` relation verified.
4. **SCENARIO_22 (Checkpoint Recovery):**
   - Context: 3-stage plan with Stage 1 complete. Process simulated exit.
   - Action: Recover latest checkpoint.
   - Pass: `earliest_incomplete_stage == "stage-2"`, `completed_items == ["stage-1"]`.
5. **SCENARIO_30 (Sub-20ms Vector Retrieval):**
   - Context: 100 indexed memory vectors in `vec_memories`.
   - Action: Run 20 semantic vector searches.
   - Pass: Average latency < 20ms per query on local CPU.
