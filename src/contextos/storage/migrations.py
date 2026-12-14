"""
ContextOS Database Migrations Runner
Applies versioned SQL migrations tracked by schema_version table.
"""

import json
from contextlib import nullcontext
from contextos.storage.files import file_lock
from pathlib import Path
import sqlite3
import time
from typing import Dict, List, Optional
from contextos.storage.db import DatabaseManager

class MigrationRunner:
    """Discovers and applies versioned database migrations."""

    def __init__(self, db_manager: DatabaseManager, migrations_dir: Optional[Path] = None):
        self.db_manager = db_manager
        if migrations_dir:
            self.migrations_dir = Path(migrations_dir)
        else:
            packaged = Path(__file__).resolve().parents[1] / "data" / "skill" / "migrations"
            self.migrations_dir = packaged if packaged.is_dir() else Path(__file__).resolve().parents[3] / "skill" / "migrations"

    def _load_manifest(self) -> List[Dict]:
        """Load migration manifest."""
        manifest_file = self.migrations_dir / "migration_manifest.json"
        if not manifest_file.exists():
            raise FileNotFoundError(f"Missing migration manifest: {manifest_file}")
        with open(manifest_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("migrations", [])

    def _ensure_schema_version_table(self, conn: sqlite3.Connection) -> None:
        """Create schema_version table if missing."""
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_version (
                version INTEGER PRIMARY KEY,
                applied_at REAL NOT NULL
            );
            """
        )
        conn.commit()

    def _get_current_version(self, conn: sqlite3.Connection) -> int:
        """Get the latest applied version number."""
        self._ensure_schema_version_table(conn)
        row = conn.execute("SELECT MAX(version) FROM schema_version;").fetchone()
        if row and row[0] is not None:
            return int(row[0])
        return 0

    def apply_migrations(self, conn: sqlite3.Connection, db_scope: str = "project") -> int:
        path = conn.execute("PRAGMA database_list").fetchone()[2]
        with (file_lock(Path(path).with_suffix(".migration.lock")) if path else nullcontext()):
            return self._apply_migrations(conn, db_scope)

    def _apply_migrations(self, conn: sqlite3.Connection, db_scope: str = "project") -> int:
        """Apply pending migrations to the connection under the database lock."""
        current_version = self._get_current_version(conn)
        migrations = self._load_manifest()
        applied_count = 0

        for migration in migrations:
            ver = migration["version"]
            if ver > current_version:
                sql_file = self.migrations_dir / migration["file"]
                if not sql_file.exists():
                    raise FileNotFoundError(f"Migration file not found: {sql_file}")

                with open(sql_file, "r", encoding="utf-8") as f:
                    sql_content = f.read()

                # DDL, backfill and schema version commit together.
                try:
                    conn.executescript("BEGIN IMMEDIATE;\n" + sql_content + f"\nINSERT INTO schema_version(version, applied_at) VALUES ({int(ver)}, {time.time()});\nCOMMIT;")
                except Exception:
                    conn.rollback()
                    raise
                applied_count += 1

        return applied_count

    def initialize_global(self) -> None:
        """Initialize and migrate global database."""
        with self.db_manager.get_global_connection() as conn:
            self.apply_migrations(conn, db_scope="global")

    def initialize_project(self, project_id: str) -> None:
        """Initialize and migrate a specific project database."""
        with self.db_manager.get_project_connection(project_id) as conn:
            self.apply_migrations(conn, db_scope="project")

    def initialize_all(self, active_projects: Optional[List[str]] = None) -> None:
        """Initialize global DB and optionally a list of active project DBs."""
        self.initialize_global()
        if active_projects:
            for proj_id in active_projects:
                self.initialize_project(proj_id)
