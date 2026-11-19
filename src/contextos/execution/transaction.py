"""
ContextOS Transactional Workspace Rollback (Stage-Level Undo)
Provides atomic stage transitions: snapshots workspace files before a stage,
and cleanly reverts modified, added, or deleted files if verification fails.
"""

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import shutil
import time
from typing import Any, Dict, List, Optional


@dataclass
class FileSnapshot:
    path: str
    exists: bool
    sha256: Optional[str] = None
    backup_path: Optional[str] = None


@dataclass
class StageTransaction:
    transaction_id: str
    project_id: str
    stage_id: str
    workspace_root: str
    created_at: float
    status: str  # "ACTIVE", "COMMITTED", "ROLLED_BACK"
    snapshots: Dict[str, FileSnapshot] = field(default_factory=dict)


class StageTransactionManager:
    """Manages transactional stage boundaries with automatic workspace rollback on failure."""

    def __init__(self, storage_root: Optional[Path] = None):
        self.storage_root = Path(storage_root) if storage_root else Path("contextos")
        self._active_transactions: Dict[str, StageTransaction] = {}

    def _hash_file(self, file_path: Path) -> str:
        if not file_path.is_file():
            return ""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    def begin_stage(
        self,
        project_id: str,
        stage_id: str,
        workspace_root: Path,
        tracked_files: Optional[List[str]] = None,
    ) -> StageTransaction:
        """
        Begins a transactional stage snapshot.
        If tracked_files is given, only snapshots those specific relative paths.
        Otherwise, snapshots all tracked files within workspace_root (skipping ignored dirs like .git, __pycache__).
        """
        txn_id = f"txn_{stage_id}_{int(time.time())}"
        workspace_root = Path(workspace_root).resolve()
        backup_dir = self.storage_root / "projects" / project_id / "checkpoints" / "transactions" / txn_id
        backup_dir.mkdir(parents=True, exist_ok=True)

        snapshots: Dict[str, FileSnapshot] = {}

        if tracked_files is not None:
            candidate_paths = [workspace_root / f for f in tracked_files]
        else:
            # Discover files in workspace, ignoring cache/vcs
            candidate_paths = []
            for p in workspace_root.rglob("*"):
                if p.is_file():
                    parts = p.parts
                    if any(ignored in parts for ignored in [".git", "__pycache__", ".pytest_cache", "contextos", ".venv", "node_modules"]):
                        continue
                    candidate_paths.append(p)

        for path in candidate_paths:
            rel_path = path.relative_to(workspace_root).as_posix()
            if path.exists() and path.is_file():
                file_hash = self._hash_file(path)
                # Store a physical backup copy
                backup_file = backup_dir / rel_path
                backup_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, backup_file)
                snapshots[rel_path] = FileSnapshot(
                    path=rel_path,
                    exists=True,
                    sha256=file_hash,
                    backup_path=str(backup_file),
                )
            else:
                snapshots[rel_path] = FileSnapshot(
                    path=rel_path,
                    exists=False,
                )

        txn = StageTransaction(
            transaction_id=txn_id,
            project_id=project_id,
            stage_id=stage_id,
            workspace_root=str(workspace_root),
            created_at=time.time(),
            status="ACTIVE",
            snapshots=snapshots,
        )

        self._active_transactions[txn_id] = txn
        return txn

    def commit_stage(self, transaction_id: str) -> None:
        """Commits the stage transaction and cleans up backup artifacts."""
        txn = self._active_transactions.get(transaction_id)
        if not txn:
            raise ValueError(f"Unknown or expired transaction {transaction_id}")

        txn.status = "COMMITTED"
        # Cleanup backup directory
        backup_dir = self.storage_root / "projects" / txn.project_id / "checkpoints" / "transactions" / txn.transaction_id
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)
        del self._active_transactions[transaction_id]

    def rollback_stage(self, transaction_id: str) -> Dict[str, Any]:
        """
        Reverts any workspace mutations (modifications, additions, deletions)
        back to the exact pre-stage snapshot state.
        """
        txn = self._active_transactions.get(transaction_id)
        if not txn:
            raise ValueError(f"Unknown or expired transaction {transaction_id}")

        workspace_root = Path(txn.workspace_root)
        reverted_files: List[str] = []
        deleted_created_files: List[str] = []
        restored_deleted_files: List[str] = []

        # 1. Check all files recorded in the snapshot
        for rel_path, snap in txn.snapshots.items():
            current_path = workspace_root / rel_path
            if snap.exists:
                # File originally existed
                if not current_path.exists():
                    # It was deleted during the stage: restore it
                    if snap.backup_path and Path(snap.backup_path).is_file():
                        current_path.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(snap.backup_path, current_path)
                        restored_deleted_files.append(rel_path)
                else:
                    # File exists: check if modified
                    current_hash = self._hash_file(current_path)
                    if current_hash != snap.sha256:
                        # Revert back to backup
                        if snap.backup_path and Path(snap.backup_path).is_file():
                            shutil.copy2(snap.backup_path, current_path)
                            reverted_files.append(rel_path)
            else:
                # File did NOT exist originally: if created during stage, delete it
                if current_path.exists() and current_path.is_file():
                    current_path.unlink()
                    deleted_created_files.append(rel_path)

        # 2. Check for any brand new files created in workspace root not in snapshots
        # (Only if full workspace was scanned)
        for p in workspace_root.rglob("*"):
            if p.is_file():
                parts = p.parts
                if any(ignored in parts for ignored in [".git", "__pycache__", ".pytest_cache", "contextos", ".venv", "node_modules"]):
                    continue
                rel = p.relative_to(workspace_root).as_posix()
                if rel not in txn.snapshots:
                    # Newly created file during this stage!
                    p.unlink()
                    deleted_created_files.append(rel)

        txn.status = "ROLLED_BACK"

        # Cleanup backup directory
        backup_dir = self.storage_root / "projects" / txn.project_id / "checkpoints" / "transactions" / txn.transaction_id
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)

        return {
            "transaction_id": transaction_id,
            "status": "ROLLED_BACK",
            "reverted_files": reverted_files,
            "deleted_created_files": deleted_created_files,
            "restored_deleted_files": restored_deleted_files,
        }
