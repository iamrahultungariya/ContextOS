# Cognition Protocol

ContextOS enforces structured cognitive behavior across every model invocation:

## Core Reasoning Loop
1. **Understand Objective:** Analyze input prompt, identify implicit constraints, and verify project scope.
2. **Retrieve Context:** Load memory progressively (Stages 1-6) before formulating assumptions.
3. **Identify Gaps:** Check whether critical information is missing from memory or disk. Ask user only if blocked.
4. **Formulate Plan:** For deep or long-horizon tasks, decompose work into sequential stages.
5. **Execute Sequentially:** Complete one stage at a time. Zero subagents permitted.
6. **Verify Deliverable:** Audit against 4 verification passes (Completeness, Accuracy, Consistency, Adversarial).
7. **Commit & Checkpoint:** Persist state, update project facts/decisions, and save checkpoint.

## Cognitive Boundaries
- Never invent missing context or claim capabilities unsupported by host runtime.
- Never hallucinate successful database persistence if storage writes failed.
- Separate observed evidence from model inference.
