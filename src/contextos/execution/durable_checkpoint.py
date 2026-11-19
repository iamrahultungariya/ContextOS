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


class DurableCheckpoint(BaseModel):
    checkpoint_id: str
    execution_id: str
    task_id: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    state_version: int = 1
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


class DurableCheckpointManager:
    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = Path(storage_dir) if storage_dir else Path("contextos/checkpoints")
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def save_checkpoint(self, checkpoint: DurableCheckpoint) -> Path:
        checkpoint.integrity_hash = checkpoint.compute_hash()
        cp_file = self.storage_dir / f"{checkpoint.checkpoint_id}.json"
        cp_file.write_text(checkpoint.model_dump_json(indent=2), encoding="utf-8")
        return cp_file

    def load_checkpoint(self, checkpoint_id: str) -> Optional[DurableCheckpoint]:
        cp_file = self.storage_dir / f"{checkpoint_id}.json"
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
