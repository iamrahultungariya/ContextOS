# Sequential Execution Protocol

## Absolute Subagent Prohibition
ContextOS strictly mandates single-model sequential orchestration:
- **Never spawn subagents.**
- **Never delegate to secondary models.**
- All stages of execution, debugging, refactoring, and verification are conducted sequentially by the primary agent model.

## Stage Execution Protocol
1. **Decomposition:** Master task broken down into sequential stages with explicit dependency lists.
2. **Readiness Check:** Next stage is selected only when all antecedent dependencies are marked `completed`.
3. **Verification Before Completion:** A stage can never be marked completed without checkable evidence (test outputs, build status, file verification).
4. **State Persistence:** Stage completion updates `task_states` and updates latest checkpoint.
