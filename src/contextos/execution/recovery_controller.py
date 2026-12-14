"""ContextOS Safe Recovery Controller & Side-Effect Reconciliation.

Reconstructs interrupted execution state from cryptographically verified checkpoints.
Ensures previously completed side-effects are reconciled and never duplicated.
"""

from __future__ import annotations

from typing import Any, Dict, Optional
from .durable_checkpoint import DurableCheckpointManager, DurableCheckpoint


class RecoveryController:
    def __init__(self, checkpoint_manager: Optional[DurableCheckpointManager] = None):
        self.checkpoint_manager = checkpoint_manager or DurableCheckpointManager()

    def find_latest_checkpoint(self, execution_id: str, project_id: Optional[str] = None) -> Optional[DurableCheckpoint]:
        storage_dir = self.checkpoint_manager.storage_dir
        matching = []
        for f in storage_dir.glob("*.json"):
            cp = self.checkpoint_manager.load_checkpoint(f.stem)
            if cp and cp.execution_id == execution_id and (project_id is None or cp.project_id == project_id):
                matching.append(cp)

        if not matching:
            return None
        # Sort by created_at descending
        matching.sort(key=lambda x: x.created_at, reverse=True)
        return matching[0]

    def detect_interruption(self, execution_id: str) -> bool:
        latest = self.find_latest_checkpoint(execution_id)
        if latest and len(latest.pending_stages) > 0:
            return True
        return False

    def recover(self, execution_id: str, project_id: Optional[str] = None) -> Dict[str, Any]:
        cp = self.find_latest_checkpoint(execution_id, project_id=project_id)
        if not cp:
            return {
                "success": False,
                "error": f"No checkpoint found for execution_id '{execution_id}'"
            }

        # Verify integrity
        if not self.checkpoint_manager.verify_integrity(cp):
            return {
                "success": False,
                "error": f"Checkpoint integrity verification failed for '{cp.checkpoint_id}': tampering detected."
            }

        resume_from = cp.pending_stages[0] if cp.pending_stages else None

        return {
            "success": True,
            "execution_id": execution_id,
            "checkpoint_id": cp.checkpoint_id,
            "already_completed": cp.completed_stages,
            "pending_stages": cp.pending_stages,
            "resume_from_stage": resume_from,
            "validated_outputs": cp.validated_outputs,
            "next_action": cp.next_action
        }
