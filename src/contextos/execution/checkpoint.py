"""
ContextOS Checkpoint & Recovery Engine
Enables crash-safe session resumption across process interruptions without restarting completed work.
"""

import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
import uuid

from contextos.models.entities import TaskCheckpoint, compute_sha256
from contextos.storage.db import DatabaseManager

class CheckpointRecoveryEngine:
    """Creates transactional checkpoints and safely recovers execution states."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def create_checkpoint(
        self,
        project_id: str,
        chat_id: str,
        task_id: str,
        stage_id: str,
        completed_items: List[str],
        pending_items: List[str],
        blockers: Optional[List[str]] = None,
        next_action: str = "",
        referenced_files: Optional[List[str]] = None,
        state_metadata: Optional[Dict[str, Any]] = None,
    ) -> TaskCheckpoint:
        """Create and store a persistent checkpoint."""
        cp_id = f"chk_{uuid.uuid4().hex[:12]}"
        now = time.time()
        blockers_list = blockers or []
        files = referenced_files or []
        self.db_manager.ensure_project_directories(project_id)

        # Record referenced file hashes for integrity verification during recovery
        file_hashes: Dict[str, str] = {}
        for fpath_str in files:
            p = Path(fpath_str)
            if p.exists() and p.is_file():
                file_hashes[fpath_str] = compute_sha256(p.read_text(encoding="utf-8", errors="ignore"))

        state_dict = {
            "metadata": state_metadata or {},
            "file_hashes": file_hashes,
        }

        with self.db_manager.get_project_connection(project_id) as conn:
            # Ensure parent project exists for foreign key
            conn.execute(
                """
                INSERT OR IGNORE INTO projects (project_id, project_name, created_at, updated_at, status)
                VALUES (?, ?, ?, ?, 'active');
                """,
                (project_id, project_id, now, now),
            )

            conn.execute(
                """
                INSERT INTO task_checkpoints (
                    checkpoint_id, chat_id, project_id, task_id, stage_id,
                    state_json, completed_items, pending_items, blockers,
                    next_action, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    cp_id,
                    chat_id,
                    project_id,
                    task_id,
                    stage_id,
                    json.dumps(state_dict),
                    json.dumps(completed_items),
                    json.dumps(pending_items),
                    json.dumps(blockers_list),
                    next_action,
                    now,
                ),
            )
            conn.commit()

        # Write YAML checkpoint snapshot to disk
        proj_dir = self.db_manager.ensure_project_directories(project_id)
        cp_yaml = proj_dir / "checkpoints" / f"{cp_id}.yaml"
        with open(cp_yaml, "w", encoding="utf-8") as f:
            f.write(f"# ContextOS Checkpoint {cp_id}\n")
            f.write(f"checkpoint_id: {cp_id}\n")
            f.write(f"project_id: {project_id}\n")
            f.write(f"chat_id: {chat_id}\n")
            f.write(f"task_id: {task_id}\n")
            f.write(f"stage_id: {stage_id}\n")
            f.write(f"next_action: \"{next_action}\"\n")
            f.write(f"timestamp: {now}\n")

        return TaskCheckpoint(
            checkpoint_id=cp_id,
            chat_id=chat_id,
            project_id=project_id,
            task_id=task_id,
            stage_id=stage_id,
            state_json=state_dict,
            completed_items=completed_items,
            pending_items=pending_items,
            blockers=blockers_list,
            next_action=next_action,
            created_at=now,
        )

    def recover_latest_checkpoint(
        self, project_id: str, chat_id: str
    ) -> Dict[str, Any]:
        """
        Executes Section 11 Recovery Procedure:
        1. Loads the latest checkpoint.
        2. Validates project/chat identity.
        3. Reconciles referenced files and checksums.
        4. Identifies completed and incomplete stages.
        5. Returns recovery state dictionary.
        """
        with self.db_manager.get_project_connection(project_id) as conn:
            row = conn.execute(
                """
                SELECT * FROM task_checkpoints
                WHERE project_id = ? AND chat_id = ?
                ORDER BY created_at DESC LIMIT 1;
                """,
                (project_id, chat_id),
            ).fetchone()

            if not row:
                return {"recovered": False, "reason": "No checkpoint found."}

            state_dict = json.loads(row["state_json"])
            completed = json.loads(row["completed_items"]) if row["completed_items"] else []
            pending = json.loads(row["pending_items"]) if row["pending_items"] else []
            blockers = json.loads(row["blockers"]) if row["blockers"] else []

            # Verify referenced file consistency
            file_hashes = state_dict.get("file_hashes", {})
            file_conflicts: List[str] = []
            for fpath_str, expected_hash in file_hashes.items():
                p = Path(fpath_str)
                if not p.exists():
                    file_conflicts.append(f"Missing referenced file: {fpath_str}")
                else:
                    curr_hash = compute_sha256(p.read_text(encoding="utf-8", errors="ignore"))
                    if curr_hash != expected_hash:
                        file_conflicts.append(f"File modified since checkpoint: {fpath_str}")

            earliest_incomplete = pending[0] if pending else None

            return {
                "recovered": True,
                "checkpoint_id": row["checkpoint_id"],
                "project_id": row["project_id"],
                "chat_id": row["chat_id"],
                "task_id": row["task_id"],
                "last_stage": row["stage_id"],
                "completed_items": completed,
                "pending_items": pending,
                "earliest_incomplete_stage": earliest_incomplete,
                "blockers": blockers,
                "next_action": row["next_action"],
                "file_conflicts": file_conflicts,
                "timestamp": row["created_at"],
            }
