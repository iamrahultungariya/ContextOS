"""
ContextOS Backup & Recovery Engine
Implements atomic SQLite online backups, integrity checks, and restore procedures.
"""

from pathlib import Path
import sqlite3
import time
import uuid
from contextos.storage.files import contained_path, validate_id
from typing import Optional
from contextos.storage.db import DatabaseManager

class BackupManager:
    """Manages transactional database backups and disaster recovery."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self.backups_dir = self.db_manager.backups_dir
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    def backup_project(self, project_id: str) -> Path:
        """
        Create a consistent online backup of a project database using SQLite backup API.
        """
        ts = int(time.time())
        dest_file = contained_path(self.backups_dir, f"project_{validate_id(project_id)}_{ts}_{uuid.uuid4().hex}.sqlite")

        # Use SQLite backup API to copy from active WAL connection to destination DB
        with self.db_manager.get_project_connection(project_id) as src_conn:
            dst_conn = sqlite3.connect(str(dest_file))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()

        return dest_file

    def backup_global(self) -> Path:
        """Create a consistent online backup of the global database."""
        ts = int(time.time())
        dest_file = contained_path(self.backups_dir, f"global_{ts}_{uuid.uuid4().hex}.sqlite")

        with self.db_manager.get_global_connection() as src_conn:
            dst_conn = sqlite3.connect(str(dest_file))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()

        return dest_file

    def verify_backup_integrity(self, backup_file: Path) -> bool:
        """Verify the integrity of a backup SQLite file using PRAGMA integrity_check."""
        if not backup_file.exists():
            return False
        try:
            conn = sqlite3.connect(str(backup_file))
            try:
                cursor = conn.cursor()
                cursor.execute("PRAGMA integrity_check;")
                result = cursor.fetchone()
                return bool(result and result[0] == "ok")
            finally:
                conn.close()
        except Exception:
            return False

    def restore_project(self, project_id: str, backup_file: Path) -> bool:
        """
        Restore a project database from a verified backup file.
        Uses SQLite backup API to safely restore in-place.
        """
        if not self.verify_backup_integrity(backup_file):
            return False

        src_conn = sqlite3.connect(str(backup_file))
        try:
            with self.db_manager.get_project_connection(project_id) as dst_conn:
                src_conn.backup(dst_conn)
            return True
        finally:
            src_conn.close()

    def restore_global(self, backup_file: Path) -> bool:
        """Restore the global database from a verified backup file."""
        if not self.verify_backup_integrity(backup_file):
            return False

        src_conn = sqlite3.connect(str(backup_file))
        try:
            with self.db_manager.get_global_connection() as dst_conn:
                src_conn.backup(dst_conn)
            return True
        finally:
            src_conn.close()
