"""
ContextOS Transactional Workspace Rollback (Stage-Level Undo)
Provides atomic stage transitions: snapshots workspace files before a stage,
and cleanly reverts modified, added, or deleted files if verification fails.
"""

from dataclasses import asdict, dataclass, field
import hashlib
import json
from pathlib import Path
import shutil
import time
import uuid
from contextos.storage.files import atomic_write, contained_path, validate_id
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
    full_workspace: bool = False


class StageTransactionManager:
    """Manages transactional stage boundaries with automatic workspace rollback on failure."""

    def __init__(self, storage_root: Optional[Path] = None):
        self.storage_root = Path(storage_root) if storage_root else Path("contextos")
        self.storage_root = self.storage_root.resolve()
        self._active_transactions: Dict[str, StageTransaction] = {}

    def _directory(self, txn):
        return contained_path(self.storage_root, "projects", validate_id(txn.project_id), "checkpoints", "transactions", validate_id(txn.transaction_id))

    def _load(self, transaction_id):
        validate_id(transaction_id)
        matches = list(self.storage_root.glob(f"projects/*/checkpoints/transactions/{transaction_id}/transaction.json"))
        if len(matches) != 1:
            raise ValueError(f"Unknown or expired transaction {transaction_id}")
        data = json.loads(contained_path(self.storage_root, str(matches[0])).read_text(encoding="utf-8"))
        data["snapshots"] = {k: FileSnapshot(**v) for k, v in data["snapshots"].items()}
        txn = StageTransaction(**data)
        if txn.transaction_id != transaction_id or txn.status != "ACTIVE":
            raise ValueError("Transaction is not active")
        if self._directory(txn) != matches[0].parent.resolve():
            raise ValueError("Inconsistent transaction metadata")
        return txn

    def _included(self, path, workspace_root):
        relative = path.relative_to(workspace_root)
        if any(part in {".git", "__pycache__", ".pytest_cache", ".venv", "node_modules"} for part in relative.parts):
            return False
        return not path.resolve().is_relative_to(self.storage_root) and not path.is_symlink()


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
        validate_id(project_id)
        validate_id(stage_id)
        txn_id = f"txn_{uuid.uuid4().hex}"
        workspace_root = Path(workspace_root).resolve()
        backup_dir = contained_path(self.storage_root, "projects", project_id, "checkpoints", "transactions", txn_id)
        backup_dir.mkdir(parents=True, exist_ok=True)

        snapshots: Dict[str, FileSnapshot] = {}

        if tracked_files is not None:
            candidate_paths = [contained_path(workspace_root, f) for f in tracked_files]
        else:
            # Discover files in workspace, ignoring cache/vcs
            candidate_paths = []
            for p in workspace_root.rglob("*"):
                if p.is_file():
                    if not self._included(p, workspace_root):
                        continue
                    candidate_paths.append(p)

        for path in candidate_paths:
            if not path.is_relative_to(workspace_root) or path.resolve() != path or path.is_relative_to(self.storage_root):
                raise ValueError("Unsafe snapshot path")
            if path.exists() and not path.is_file():
                raise ValueError("Tracked paths must be files")
            rel_path = path.relative_to(workspace_root).as_posix()
            if path.exists() and path.is_file():
                file_hash = self._hash_file(path)
                # Store a physical backup copy
                backup_file = backup_dir / "files" / rel_path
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
            full_workspace=tracked_files is None,
        )

        atomic_write(backup_dir / "transaction.json", json.dumps(asdict(txn)))
        self._active_transactions[txn_id] = txn
        return txn

    def commit_stage(self, transaction_id: str) -> None:
        """Commits the stage transaction and cleans up backup artifacts."""
        txn = self._load(transaction_id)
        if not txn:
            raise ValueError(f"Unknown or expired transaction {transaction_id}")

        txn.status = "COMMITTED"
        # Cleanup backup directory
        backup_dir = self._directory(txn)
        atomic_write(backup_dir / "transaction.json", json.dumps(asdict(txn)))
        self._active_transactions.pop(transaction_id, None)
        shutil.rmtree(backup_dir)

    def rollback_stage(self, transaction_id: str) -> Dict[str, Any]:
        """
        Reverts any workspace mutations (modifications, additions, deletions)
        back to the exact pre-stage snapshot state.
        """
        txn = self._load(transaction_id)
        if not txn:
            raise ValueError(f"Unknown or expired transaction {transaction_id}")

        workspace_root = Path(txn.workspace_root).resolve()
        # Validate every target and backup before making any mutations.
        for relative, snapshot in txn.snapshots.items():
            target = contained_path(workspace_root, relative)
            if target != workspace_root / relative or target.is_relative_to(self.storage_root):
                raise ValueError("Rollback target changed or points to storage")
            if snapshot.exists:
                expected = contained_path(self._directory(txn), "files", relative)
                if not snapshot.backup_path or Path(snapshot.backup_path).resolve() != expected or self._hash_file(expected) != snapshot.sha256:
                    raise ValueError("Missing or corrupted transaction backup")
        reverted_files: List[str] = []
        deleted_created_files: List[str] = []
        restored_deleted_files: List[str] = []

        # 1. Check all files recorded in the snapshot
        for rel_path, snap in txn.snapshots.items():
            current_path = contained_path(workspace_root, rel_path)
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
        for p in (workspace_root.rglob("*") if txn.full_workspace else []):
            if p.is_file():
                if not self._included(p, workspace_root):
                    continue
                rel = p.relative_to(workspace_root).as_posix()
                if rel not in txn.snapshots:
                    # Newly created file during this stage!
                    contained_path(workspace_root, rel).unlink()
                    deleted_created_files.append(rel)

        txn.status = "ROLLED_BACK"

        # Cleanup backup directory
        backup_dir = self._directory(txn)
        atomic_write(backup_dir / "transaction.json", json.dumps(asdict(txn)))
        self._active_transactions.pop(transaction_id, None)
        shutil.rmtree(backup_dir)

        return {
            "transaction_id": transaction_id,
            "status": "ROLLED_BACK",
            "reverted_files": reverted_files,
            "deleted_created_files": deleted_created_files,
            "restored_deleted_files": restored_deleted_files,
        }
