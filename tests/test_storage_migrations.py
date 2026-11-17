import pytest
from pathlib import Path

def test_database_manager_and_migrations(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    runner.initialize_all()

    # 1. Test global database schema and properties
    with db_mgr.get_global_connection() as conn:
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert journal_mode.lower() == "wal"
        foreign_keys = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert foreign_keys == 1

        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
        expected_global_tables = [
            "schema_version",
            "global_preferences",
            "global_knowledge",
            "global_references",
            "global_memory_relations",
            "global_settings",
            "global_migrations",
        ]
        for tbl in expected_global_tables:
            assert tbl in tables

    # 2. Test project database isolation and schema
    proj_id_1 = "proj-001"
    proj_id_2 = "proj-002"

    runner.initialize_project(proj_id_1)
    runner.initialize_project(proj_id_2)

    with db_mgr.get_project_connection(proj_id_1) as conn1:
        # Check WAL mode
        assert conn1.execute("PRAGMA journal_mode;").fetchone()[0].lower() == "wal"

        # Check sqlite-vec loaded
        vec_ver = conn1.execute("SELECT vec_version();").fetchone()[0]
        assert vec_ver.startswith("v0.")

        # Check tables in project 1
        tables1 = [r[0] for r in conn1.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
        expected_project_tables = [
            "schema_version",
            "projects",
            "chats",
            "messages",
            "chat_memory",
            "project_facts",
            "decisions",
            "task_checkpoints",
            "artifacts",
            "memory_relations",
            "embeddings",
            "file_index",
            "task_states",
        ]
        for tbl in expected_project_tables:
            assert tbl in tables1

        # Insert a fact into project 1
        conn1.execute(
            """
            INSERT INTO projects (project_id, project_name, status)
            VALUES (?, ?, ?)
            """,
            (proj_id_1, "Alpha Project", "active"),
        )
        conn1.execute(
            """
            INSERT INTO project_facts (fact_id, project_id, category, content, confidence, verification_status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("f-1", proj_id_1, "architecture", "Fact for Project 1", 1.0, "verified"),
        )
        conn1.commit()

    # Verify project 2 does NOT see project 1's records
    with db_mgr.get_project_connection(proj_id_2) as conn2:
        count = conn2.execute("SELECT COUNT(*) FROM project_facts;").fetchone()[0]
        assert count == 0
