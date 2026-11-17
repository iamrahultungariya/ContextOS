# Memory Integrity Protocol

ContextOS prioritizes memory reliability over raw storage volume:

## 1. Contradiction Resolution & Supersession
- When an existing fact or decision is updated:
  - Do NOT silently overwrite the prior record.
  - Mark previous record `verification_status = 'superseded'` and `status = 'superseded'`.
  - Store new record with incremented version.
  - Insert lineage relation in `memory_relations` (`supersedes`).

## 2. Provenance Classifications
Every fact or memory entry must carry an explicit classification:
- `user_instruction`: Directly given by user.
- `verified_fact`: Confirmed by automated test or direct observation.
- `observed_fact`: Detected in logs or outputs.
- `ai_inference`: Derived by reasoning; lower confidence.
- `assumption`: Tentative working assumption; must be validated.
- `external_reference`: Linked documentation or API spec.
- `outdated_information`: Explicitly superseded.

## 3. Database Transactions & Integrity
- All multi-table updates execute inside SQLite transactions (`BEGIN IMMEDIATE`).
- WAL mode prevents locking contention.
- `PRAGMA integrity_check;` is run periodically and after backups.
