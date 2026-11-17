import pytest
import time
from pathlib import Path

def test_jsonl_archive_append_read_and_integrity(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.jsonl_archive import JSONLArchive
    from contextos.models.entities import Message

    db_mgr = DatabaseManager(root_dir=tmp_path)
    archive = JSONLArchive(db_manager=db_mgr)

    proj_id = "proj-test"
    chat_id = "chat-001"

    msg1 = Message(
        message_id="msg-1",
        chat_id=chat_id,
        sequence_number=1,
        role="user",
        content="Hello ContextOS, start architecture planning",
        timestamp=time.time(),
    )
    msg2 = Message(
        message_id="msg-2",
        chat_id=chat_id,
        sequence_number=2,
        role="assistant",
        content="I have received your instruction and initialized the plan.",
        timestamp=time.time(),
    )

    archive.append_message(proj_id, chat_id, msg1)
    archive.append_message(proj_id, chat_id, msg2)

    # Read messages back
    messages = archive.read_messages(proj_id, chat_id)
    assert len(messages) == 2
    assert messages[0].content == msg1.content
    assert messages[1].content == msg2.content

    # Verify integrity
    assert archive.verify_archive_integrity(proj_id, chat_id) is True

    # Tamper with archive file and verify detection
    archive_file = tmp_path / "projects" / proj_id / "archive" / f"{chat_id}.jsonl"
    with open(archive_file, "a", encoding="utf-8") as f:
        f.write('{"tampered": true}\n')

    assert archive.verify_archive_integrity(proj_id, chat_id) is False

def test_snapshot_generator(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.storage.snapshots import SnapshotManager

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    runner.initialize_all()

    proj_id = "proj-snap"
    chat_id = "chat-100"
    runner.initialize_project(proj_id)

    # Populate project facts & chat
    with db_mgr.get_project_connection(proj_id) as conn:
        conn.execute("INSERT INTO projects (project_id, project_name, description) VALUES (?, ?, ?);",
                     (proj_id, "Snapshot Test Project", "Testing markdown generation"))
        conn.execute("INSERT INTO chats (chat_id, project_id, title) VALUES (?, ?, ?);",
                     (chat_id, proj_id, "Planning Session"))
        conn.execute("INSERT INTO project_facts (fact_id, project_id, category, content, confidence, verification_status) VALUES (?, ?, ?, ?, ?, ?);",
                     ("f-1", proj_id, "architecture", "Uses SQLite WAL mode", 1.0, "verified"))
        conn.execute("INSERT INTO decisions (decision_id, project_id, chat_id, decision, rationale) VALUES (?, ?, ?, ?, ?);",
                     ("d-1", proj_id, chat_id, "Adopt local FastEmbed", "Eliminate cloud API dependencies"))
        conn.commit()

    snapshot_mgr = SnapshotManager(db_manager=db_mgr)
    proj_snap_path = snapshot_mgr.generate_project_snapshot(proj_id)
    assert proj_snap_path.exists()
    content = proj_snap_path.read_text(encoding="utf-8")
    assert "Snapshot Test Project" in content
    assert "Uses SQLite WAL mode" in content
    assert "Adopt local FastEmbed" in content

    chat_snap_path = snapshot_mgr.generate_chat_snapshot(proj_id, chat_id)
    assert chat_snap_path.exists()
    chat_content = chat_snap_path.read_text(encoding="utf-8")
    assert "chat_id: chat-100" in chat_content
    assert "Adopt local FastEmbed" in chat_content

def test_backup_and_restore(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.storage.backup import BackupManager

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    proj_id = "proj-backup"
    runner.initialize_project(proj_id)

    with db_mgr.get_project_connection(proj_id) as conn:
        conn.execute("INSERT INTO projects (project_id, project_name) VALUES (?, ?);",
                     (proj_id, "Backup Test"))
        conn.execute("INSERT INTO project_facts (fact_id, project_id, category, content) VALUES (?, ?, ?, ?);",
                     ("f-100", proj_id, "test", "Crucial fact to be restored"))
        conn.commit()

    backup_mgr = BackupManager(db_manager=db_mgr)
    backup_file = backup_mgr.backup_project(proj_id)
    assert backup_file.exists()
    assert backup_mgr.verify_backup_integrity(backup_file) is True

    # Corrupt or wipe project database
    db_path = db_mgr.get_project_db_path(proj_id)
    with db_mgr.get_project_connection(proj_id) as conn:
        conn.execute("DELETE FROM project_facts;")
        conn.commit()

    with db_mgr.get_project_connection(proj_id) as conn:
        assert conn.execute("SELECT COUNT(*) FROM project_facts;").fetchone()[0] == 0

    # Restore from backup
    assert backup_mgr.restore_project(proj_id, backup_file) is True

    with db_mgr.get_project_connection(proj_id) as conn:
        count = conn.execute("SELECT COUNT(*) FROM project_facts WHERE fact_id = 'f-100';").fetchone()[0]
        assert count == 1
