"""
ContextOS Memory Drift & Staleness Engine
Anchors project facts and decisions to source files on disk. Detects code divergence,
marking outdated memories as NEEDS_REVALIDATION or INVALIDATED.
"""

from dataclasses import dataclass
import hashlib
import uuid
from contextos.storage.files import contained_path
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
from contextos.storage.db import DatabaseManager


@dataclass
class DriftReport:
    memory_id: str
    source_file: str
    source_symbol: Optional[str]
    expected_hash: str
    actual_hash: Optional[str]
    status: str  # "VERIFIED", "NEEDS_REVALIDATION", "INVALIDATED"
    confidence_multiplier: float
    message: str


class MemoryDriftEngine:
    """Monitors code changes and invalidates/downgrades confidence of drifting memories."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def _hash_file(self, file_path: Path) -> Optional[str]:
        if not file_path.is_file():
            return None
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    def anchor_memory(
        self,
        project_id: str,
        memory_id: str,
        workspace_root: Path,
        relative_file_path: str,
        symbol: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Binds a memory record to a specific disk file and records its baseline hash."""
        target_file = contained_path(Path(workspace_root), relative_file_path)
        if not target_file.is_file():
            raise FileNotFoundError(f"Cannot anchor to non-existent file {target_file}")

        file_hash = self._hash_file(target_file)
        now = time.time()

        with self.db_manager.get_project_connection(project_id) as conn:
            # Check if memory_anchors table exists, if not create it
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_anchors (
                    anchor_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    memory_id TEXT NOT NULL,
                    source_file TEXT NOT NULL,
                    source_symbol TEXT,
                    source_hash TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'VERIFIED',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                """
            )
            anchor_id = f"anc_{uuid.uuid4().hex}"
            conn.execute(
                """
                INSERT OR REPLACE INTO memory_anchors (
                    anchor_id, project_id, memory_id, source_file, source_symbol, source_hash, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'VERIFIED', ?, ?);
                """,
                (anchor_id, project_id, memory_id, relative_file_path, symbol, file_hash, now, now),
            )
            conn.commit()

        return {
            "anchor_id": anchor_id,
            "memory_id": memory_id,
            "source_file": relative_file_path,
            "source_symbol": symbol,
            "source_hash": file_hash,
            "status": "VERIFIED",
        }

    def evaluate_drift(
        self,
        project_id: str,
        workspace_root: Path,
        memory_id: Optional[str] = None,
    ) -> List[DriftReport]:
        """
        Evaluates memory anchors against current disk state.
        Returns drift reports and updates anchor statuses in database.
        """
        reports: List[DriftReport] = []
        workspace_root = Path(workspace_root)

        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_anchors (
                    anchor_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    memory_id TEXT NOT NULL,
                    source_file TEXT NOT NULL,
                    source_symbol TEXT,
                    source_hash TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'VERIFIED',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                """
            )
            if memory_id:
                rows = conn.execute(
                    "SELECT * FROM memory_anchors WHERE project_id = ? AND memory_id = ?;",
                    (project_id, memory_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM memory_anchors WHERE project_id = ?;",
                    (project_id,),
                ).fetchall()

            now = time.time()
            for r in rows:
                mid = r["memory_id"]
                s_file = r["source_file"]
                s_symbol = r["source_symbol"]
                expected_hash = r["source_hash"]

                disk_path = contained_path(workspace_root, s_file)
                if not disk_path.exists():
                    status = "INVALIDATED"
                    actual_hash = None
                    mult = 0.1
                    msg = f"Source file {s_file} was deleted from workspace."
                else:
                    actual_hash = self._hash_file(disk_path)
                    if actual_hash == expected_hash:
                        status = "VERIFIED"
                        mult = 1.0
                        msg = "Source file matches recorded hash."
                    else:
                        status = "NEEDS_REVALIDATION"
                        mult = 0.5
                        msg = f"Source file {s_file} modified on disk. Code has drifted."

                # Update database
                conn.execute(
                    "UPDATE memory_anchors SET status = ?, updated_at = ? WHERE anchor_id = ?;",
                    (status, now, r["anchor_id"]),
                )

                reports.append(
                    DriftReport(
                        memory_id=mid,
                        source_file=s_file,
                        source_symbol=s_symbol,
                        expected_hash=expected_hash,
                        actual_hash=actual_hash,
                        status=status,
                        confidence_multiplier=mult,
                        message=msg,
                    )
                )

            conn.commit()

        return reports
