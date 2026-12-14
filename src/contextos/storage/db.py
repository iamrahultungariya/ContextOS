"""
ContextOS Database Manager
Manages isolated SQLite database connections, WAL mode, foreign keys, and sqlite-vec extension.
"""

from contextlib import contextmanager
from functools import wraps
from pathlib import Path
import random
import sqlite3
import time
from typing import Any, Callable, Generator, Optional, TypeVar, Union
import sqlite_vec
from contextos.storage.files import contained_path, validate_id

from contextos.config import ContextOSConfig, load_config

F = TypeVar("F", bound=Callable[..., Any])

def with_db_retry(
    max_retries: int = 5,
    base_delay_ms: int = 50,
    max_delay_ms: int = 2000,
) -> Callable[[F], F]:
    """
    Decorator for retrying SQLite operations encountering database lock contention
    using exponential backoff with randomized jitter.
    """
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            attempts = 0
            while True:
                try:
                    return func(*args, **kwargs)
                except sqlite3.OperationalError as e:
                    attempts += 1
                    err_str = str(e).lower()
                    if ("locked" in err_str or "busy" in err_str) and attempts <= max_retries:
                        delay_ms = min(max_delay_ms, base_delay_ms * (2 ** (attempts - 1)))
                        jitter = random.uniform(0.5, 1.5)
                        sleep_time = (delay_ms * jitter) / 1000.0
                        time.sleep(sleep_time)
                        continue
                    raise e
        return wrapper  # type: ignore
    return decorator

class DatabaseManager:
    """Manages SQLite connections for Global and Project scopes with WAL and sqlite-vec."""

    def __init__(self, root_dir: Optional[Union[str, Path]] = None, config: Optional[ContextOSConfig] = None):
        self.config = config or load_config()
        self.root_dir = (Path(root_dir) if root_dir else Path(self.config.storage.root_dir)).resolve()
        self.global_dir = contained_path(self.root_dir, "global")
        self.projects_dir = contained_path(self.root_dir, "projects")
        self.backups_dir = contained_path(self.root_dir, "backups")
        self.logs_dir = contained_path(self.root_dir, "logs")
        self.indexes_dir = contained_path(self.root_dir, "indexes", "model-cache")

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
        proj_dir = contained_path(self.root_dir, "projects", validate_id(project_id))
        contained_path(proj_dir, "archive").mkdir(parents=True, exist_ok=True)
        contained_path(proj_dir, "snapshots").mkdir(parents=True, exist_ok=True)
        contained_path(proj_dir, "checkpoints").mkdir(parents=True, exist_ok=True)
        contained_path(proj_dir, "attachments").mkdir(parents=True, exist_ok=True)
        contained_path(proj_dir, "exports").mkdir(parents=True, exist_ok=True)
        return proj_dir

    def get_global_db_path(self) -> Path:
        """Get absolute path to global.sqlite."""
        return contained_path(self.root_dir, "global", "global.sqlite")

    def get_project_db_path(self, project_id: str) -> Path:
        """Get absolute path to a project's project.sqlite."""
        proj_dir = self.ensure_project_directories(project_id)
        return contained_path(self.root_dir, str(proj_dir / "project.sqlite"))

    def _configure_connection(self, conn: sqlite3.Connection) -> None:
        """Apply WAL mode, foreign keys, busy timeout, and load sqlite-vec."""
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        timeout_ms = max(5000, getattr(self.config.storage, "busy_timeout_ms", 5000))
        conn.execute(f"PRAGMA busy_timeout = {timeout_ms};")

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
