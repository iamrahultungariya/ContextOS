"""
ContextOS Database Manager
Manages isolated SQLite database connections, WAL mode, foreign keys, and sqlite-vec extension.
"""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Generator, Optional, Union
import sqlite_vec

from contextos.config import ContextOSConfig, load_config

class DatabaseManager:
    """Manages SQLite connections for Global and Project scopes with WAL and sqlite-vec."""

    def __init__(self, root_dir: Optional[Union[str, Path]] = None, config: Optional[ContextOSConfig] = None):
        self.config = config or load_config()
        self.root_dir = Path(root_dir) if root_dir else Path(self.config.storage.root_dir)
        self.global_dir = self.root_dir / "global"
        self.projects_dir = self.root_dir / "projects"
        self.backups_dir = self.root_dir / "backups"
        self.logs_dir = self.root_dir / "logs"
        self.indexes_dir = self.root_dir / "indexes" / "model-cache"

        self._ensure_base_directories()

    def _ensure_base_directories(self) -> None:
        """Create base ContextOS directories."""
        self.global_dir.mkdir(parents=True, exist_ok=True)
        (self.global_dir / "memory").mkdir(exist_ok=True)
        (self.global_dir / "snapshots").mkdir(exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.indexes_dir.mkdir(parents=True, exist_ok=True)

    def ensure_project_directories(self, project_id: str) -> Path:
        """Create dedicated directory structure for a project."""
        proj_dir = self.projects_dir / project_id
        (proj_dir / "archive").mkdir(parents=True, exist_ok=True)
        (proj_dir / "snapshots").mkdir(parents=True, exist_ok=True)
        (proj_dir / "checkpoints").mkdir(parents=True, exist_ok=True)
        (proj_dir / "attachments").mkdir(parents=True, exist_ok=True)
        (proj_dir / "exports").mkdir(parents=True, exist_ok=True)
        return proj_dir

    def get_global_db_path(self) -> Path:
        """Get absolute path to global.sqlite."""
        return self.global_dir / "global.sqlite"

    def get_project_db_path(self, project_id: str) -> Path:
        """Get absolute path to a project's project.sqlite."""
        proj_dir = self.ensure_project_directories(project_id)
        return proj_dir / "project.sqlite"

    def _configure_connection(self, conn: sqlite3.Connection) -> None:
        """Apply WAL mode, foreign keys, busy timeout, and load sqlite-vec."""
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(f"PRAGMA busy_timeout = {self.config.storage.busy_timeout_ms};")

        # Load sqlite-vec extension
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)

    @contextmanager
    def get_global_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager yielding a configured global database connection."""
        db_path = self.get_global_db_path()
        conn = sqlite3.connect(str(db_path), timeout=self.config.storage.busy_timeout_ms / 1000.0)
        try:
            self._configure_connection(conn)
            yield conn
        finally:
            conn.close()

    @contextmanager
    def get_project_connection(self, project_id: str) -> Generator[sqlite3.Connection, None, None]:
        """Context manager yielding a configured project database connection."""
        db_path = self.get_project_db_path(project_id)
        conn = sqlite3.connect(str(db_path), timeout=self.config.storage.busy_timeout_ms / 1000.0)
        try:
            self._configure_connection(conn)
            yield conn
        finally:
            conn.close()
