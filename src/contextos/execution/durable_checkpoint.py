"""ContextOS Durable Checkpoint Engine with Cryptographic Verification.

Persists execution progress at milestones with SHA-256 canonical integrity hashes.
Survives process interruptions and detects tampering.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from contextos.storage.files import atomic_write, contained_path, validate_id


class DurableCheckpoint(BaseModel):
    checkpoint_id: str
    execution_id: str
    task_id: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    state_version: int = 1
    project_id: str = "default-project"
    completed_stages: List[str] = Field(default_factory=list)
    pending_stages: List[str] = Field(default_factory=list)
    validated_outputs: Dict[str, Any] = Field(default_factory=dict)
    source_refs: List[str] = Field(default_factory=list)
    next_action: str = "continue"
    integrity_hash: Optional[str] = None

    def compute_hash(self) -> str:
        data = self.model_dump(exclude={"integrity_hash"})
        canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class CheckpointBatch:
    """Manages staged milestone completion within a single atomic checkpoint."""

    def __init__(self, execution_id: str, task_id: str = "batch-task", storage_dir: Optional[Path] = None):
        self.execution_id = execution_id
        self.task_id = task_id
        self.storage_dir = storage_dir
        self.completed_stages: List[str] = []
        self.pending_stages: List[str] = []
        self.validated_outputs: Dict[str, Any] = {}
        self.source_refs: List[str] = []
        self.next_action: str = "continue"

    def mark_stage_complete(self, stage_id: str, output: Any = None, next_action: str = "continue") -> None:
        if stage_id not in self.completed_stages:
            self.completed_stages.append(stage_id)
        if stage_id in self.pending_stages:
            self.pending_stages.remove(stage_id)
        if output is not None:
            self.validated_outputs[stage_id] = output
        self.next_action = next_action

    def to_checkpoint(self, checkpoint_id: Optional[str] = None) -> DurableCheckpoint:
        cp_id = checkpoint_id or f"cp-batch-{self.execution_id[:8]}-{len(self.completed_stages)}"
        return DurableCheckpoint(
            checkpoint_id=cp_id,
            execution_id=self.execution_id,
            task_id=self.task_id,
            completed_stages=list(self.completed_stages),
            pending_stages=list(self.pending_stages),
            validated_outputs=dict(self.validated_outputs),
            source_refs=list(self.source_refs),
            next_action=self.next_action,
        )


class DurableCheckpointManager:
    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = Path(storage_dir) if storage_dir else Path("contextos/checkpoints")
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def begin_batch(self, execution_id: str, task_id: str = "batch-task") -> CheckpointBatch:
        """Begin a new checkpoint batch for batched stage persistence."""
        return CheckpointBatch(execution_id=execution_id, task_id=task_id, storage_dir=self.storage_dir)

    def flush_batch(self, batch: CheckpointBatch, checkpoint_id: Optional[str] = None) -> DurableCheckpoint:
        """Atomically persist an entire batch of completed stages in a single verified checkpoint."""
        cp = batch.to_checkpoint(checkpoint_id=checkpoint_id)
        self.save_checkpoint(cp)
        return cp

    def save_checkpoint(self, checkpoint: DurableCheckpoint) -> Path:
        checkpoint.integrity_hash = checkpoint.compute_hash()
        cp_file = contained_path(self.storage_dir, f"{validate_id(checkpoint.checkpoint_id)}.json")
        atomic_write(cp_file, checkpoint.model_dump_json(indent=2))
        return cp_file

    def load_checkpoint(self, checkpoint_id: str) -> Optional[DurableCheckpoint]:
        cp_file = contained_path(self.storage_dir, f"{validate_id(checkpoint_id)}.json")
        if not cp_file.exists():
            return None
        try:
            data = json.loads(cp_file.read_text(encoding="utf-8"))
            return DurableCheckpoint(**data)
        except Exception:
            return None

    def verify_integrity(self, checkpoint: DurableCheckpoint) -> bool:
        if not checkpoint.integrity_hash:
            return False
        return checkpoint.compute_hash() == checkpoint.integrity_hash
