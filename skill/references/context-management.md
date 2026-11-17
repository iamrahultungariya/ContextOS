# Context Management Protocol

ContextOS maximizes effective context utilization through progressive escalation and deterministic budgeting:

## Progressive Context Loading
- **Stage 1 (Current Conversation):** Active messages in current session.
- **Stage 2 (Chat Summary & Active State):** Scoped chat memory, active task status, latest checkpoint.
- **Stage 3 (Project Facts & Architecture):** Shared facts and active decisions for current project.
- **Stage 4 (Related Retrieval):** Hybrid lexical and vector retrieval across project records.
- **Stage 5 (Supporting Evidence):** File indexes and exact code references.
- **Stage 6 (Global Memory):** Global preferences when relevant.

## Priority Hierarchy (Section 8.2)
1. System and safety requirements (IMMUTABLE)
2. User instructions (IMMUTABLE)
3. Explicit task constraints (IMMUTABLE)
4. Active task state (IMMUTABLE)
5. Verified project facts (High priority)
6. Relevant decisions (Medium priority)
7. Previous execution evidence (Truncated if over budget)
8. Supporting knowledge (Pruned if over budget)
9. Low-relevance verbose tool outputs and logs (Purged first)

## Deterministic Pruning & Summarization
- When context reaches the 85% threshold, deterministic pruner strips verbose tool outputs first.
- Summaries must be validated against original message hashes to ensure no constraints were lost.
