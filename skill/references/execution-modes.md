# Execution Modes Protocol

ContextOS supports three execution modes governed by task complexity:

## 1. Quick Mode
- **Scope:** Small code tweaks, simple explanations, minor refactors, short inquiries.
- **Protocol:**
  - If user preference is not specified, prompt:
    `A. Quick response — minimal planning and faster execution.`
    `B. Deep thinking — additional analysis, planning, and verification.`
  - If user specified preference, proceed directly without redundant questions.

## 2. Deep Mode
- **Scope:** Complex programming, architecture design, multi-file refactoring, deep research.
- **Protocol:**
  - Automatically selected.
  - Never prompt user for Quick vs Deep.
  - Follow: Understand -> Constraints -> Memory Retrieval -> Plan -> Execute -> Verify -> Deliver.

## 3. Long-Horizon Mode
- **Scope:** Multi-stage system implementations, large codebase migrations, long research.
- **Protocol:**
  - Construct master sequential plan.
  - Break into staged dependencies.
  - Create initial checkpoint before execution.
  - Execute stage -> Validate -> Commit -> Checkpoint -> Next stage.
  - Single-model execution: **Zero subagent dispatches**.
