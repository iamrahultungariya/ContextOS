# Checkpoint & Recovery Protocol

## Checkpoint Generation
During long tasks, checkpoints must be created before risky operations or at stage boundaries:
- Captures `task_id`, `stage_id`, `completed_items`, `pending_items`, `blockers`, `next_action`.
- Computes SHA-256 hashes of referenced files on disk.
- Persists to SQLite `task_checkpoints` and disk YAML file.

## Recovery Workflow
Upon session resumption or crash recovery:
1. Load latest checkpoint for target `project_id` and `chat_id`.
2. Verify project identity and chat session integrity.
3. Validate referenced files against stored SHA-256 hashes. Flag external modifications.
4. Reconstruct working context up to Stage 3.
5. Identify the earliest incomplete stage in `pending_items`.
6. Resume execution from that stage without repeating completed work.
