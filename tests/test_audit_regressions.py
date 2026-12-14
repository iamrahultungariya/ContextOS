"""User-visible regression cases identified in the launch audit."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import pytest

from contextos.commands.service import ContextOSCommandService
from contextos.commands.ai.parser import AISlashCommandParser
from contextos.context.budget import ContextBudget
from contextos.context.pruner import DeterministicPruner, ContextBudgetExceeded
from contextos.execution.transaction import StageTransactionManager
from contextos.execution.durable_checkpoint import DurableCheckpoint
from contextos.execution.verifier import VerificationEngine
from contextos.storage.db import DatabaseManager
from contextos.storage.migrations import MigrationRunner
from contextos.memory.chat_memory import ChatMemoryEngine
from contextos.memory.project_memory import ProjectMemoryEngine
from contextos.retrieval.hybrid import HybridRetrievalEngine
from contextos.communication.store import ImmutableMessageStore
from contextos.communication.protocol import CACPMessage
from contextos.mcp.tools import ContextOSToolHandlers


@pytest.fixture
def memory(tmp_path):
    db = DatabaseManager(tmp_path / "data")
    MigrationRunner(db).initialize_project("p")
    chat = ChatMemoryEngine(db)
    chat.register_chat("p", "c")
    return db, chat, ProjectMemoryEngine(db)


def test_partial_rollback_survives_restart_and_preserves_unrelated(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "a").write_text("before")
    (workspace / "other").write_text("keep")
    (workspace / "transaction.json").write_text("original")
    manager = StageTransactionManager(tmp_path / "storage")
    txn = manager.begin_stage("p", "s", workspace, ["a", "new", "transaction.json"])
    (workspace / "a").write_text("after")
    (workspace / "new").write_text("temporary")
    (workspace / "transaction.json").write_text("edited")
    StageTransactionManager(tmp_path / "storage").rollback_stage(txn.transaction_id)
    assert (workspace / "a").read_text() == "before"
    assert (workspace / "other").read_text() == "keep"
    assert not (workspace / "new").exists()
    assert (workspace / "transaction.json").read_text() == "original"


def test_full_rollback_includes_contextos_source(tmp_path):
    workspace = tmp_path / "workspace"
    package = workspace / "src" / "contextos"
    package.mkdir(parents=True)
    (package / "app.py").write_text("before")
    manager = StageTransactionManager(workspace / "contextos")
    txn = manager.begin_stage("p", "s", workspace)
    (package / "app.py").write_text("after")
    manager.rollback_stage(txn.transaction_id)
    assert (package / "app.py").read_text() == "before"


@pytest.mark.parametrize("project", ["../escaped", "..", "/tmp/outside", "C:\\outside", "a/b", "CON"])
def test_project_paths_reject_escape(tmp_path, project):
    db = DatabaseManager(tmp_path)
    with pytest.raises(ValueError):
        db.get_project_db_path(project)


def test_transaction_rejects_traversal_before_mutation(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside"
    outside.write_text("keep")
    with pytest.raises(ValueError):
        StageTransactionManager(tmp_path / "store").begin_stage("p", "s", workspace, ["../outside"])
    assert outside.read_text() == "keep"


def test_execute_requires_real_adapter_and_does_not_claim_verification(tmp_path):
    service = ContextOSCommandService(tmp_path)
    result = service.execute("execute", {"request": "Create a server"})
    assert not result.success
    assert not result.data["completed_tasks"]
    message = service.message_store.get_message(result.data["cacp_message_id"])
    assert message.provenance["verification_status"] == "unverified"
    assert message.message_type == "error"


def test_slash_request_reaches_real_adapter(tmp_path, executor):
    service = ContextOSCommandService(tmp_path, executor=executor)
    assert service.capability_registry.get("orchestration.native").enabled
    result = AISlashCommandParser(service).parse_and_execute('/ctx execute "Build calculator" --mode quick')
    assert result.success
    output = next(iter(result.data["results"].values()))
    artifact = json.loads(Path(output["evidence"]).read_text())
    assert artifact["objective"] == "Build calculator"


def test_default_resume_and_project_checkpoint_scope(tmp_path):
    service = ContextOSCommandService(tmp_path)
    assert service.execute("init", {"project_id": "p"}).success
    service.handlers.register_chat("p", "c")
    service.handlers.create_checkpoint("p", "c", "t", "s", [], ["next"])
    result = service.execute("resume", {"project_id": "p", "chat_id": "c"})
    assert result.success and result.data["execution_resumed"] is False
    service.checkpoint_manager.save_checkpoint(DurableCheckpoint(checkpoint_id="other", execution_id="e", task_id="t", project_id="other"))
    assert service.execute("load-context", {"project_id": "p"}).data["last_checkpoint"] is None
    assert not service.execute("resume", {"execution_id": "e", "project_id": "p"}).success


def test_context_budget_is_enforced_without_losing_instructions():
    payload = {"instructions": "Keep this", "messages": [{"role": "assistant", "content": "word " * 10000}]}
    result = DeterministicPruner(100).prune_context(payload)
    assert result["instructions"] == "Keep this"
    assert ContextBudget().estimate_tokens(str(result)) <= 100
    with pytest.raises(ContextBudgetExceeded):
        DeterministicPruner(10).prune_context({"instructions": "word " * 1000})


def test_boolean_claims_are_not_verification():
    report = VerificationEngine().verify_deliverable(["Implement auth"], {"test_results_pass": True})
    assert not report.is_verified


def test_messages_and_zero_confidence_and_structured_search(memory):
    db, chat, project = memory
    message = chat.record_message("p", "c", "user", "needle conversation")
    fact = project.record_fact("p", "needle uncertain", confidence=0)
    search = HybridRetrievalEngine(db)
    for mode in ["fts", "structured"]:
        results = {r.id: r for r in search.search("p", "needle", mode=mode)}
        assert message.message_id in results
        assert results[fact.fact_id].confidence == 0
        assert results[fact.fact_id].score == 0


def test_concurrent_messages_have_unique_ordered_sequences(memory):
    db, chat, _ = memory
    with ThreadPoolExecutor(max_workers=4) as executor:
        messages = list(executor.map(lambda i: chat.record_message("p", "c", "user", str(i)), range(12)))
    assert sorted(m.sequence_number for m in messages) == list(range(1, 13))
    assert chat.archive.verify_archive_integrity("p", "c")
    assert len(chat.archive.read_messages("p", "c")) == 12


def test_archive_outbox_recovers_after_write_failure(memory, monkeypatch):
    db, chat, _ = memory
    original = chat.archive.append_message
    def fail(*args):
        raise OSError("disk temporarily unavailable")
    monkeypatch.setattr(chat.archive, "append_message", fail)
    message = chat.record_message("p", "c", "user", "retained")
    assert len(chat.get_messages("p", "c")) == 1
    monkeypatch.setattr(chat.archive, "append_message", original)
    assert ChatMemoryEngine(db).flush_archive("p", "c") == 1
    assert chat.archive.read_messages("p", "c")[0].message_id == message.message_id
    assert chat.flush_archive("p", "c") == 0


def test_store_reload_immutability_and_duplicate_rejection(tmp_path):
    first = ImmutableMessageStore(tmp_path)
    second = ImmutableMessageStore(tmp_path)
    message = CACPMessage(task_id="t", execution_id="e", sender="a", receiver="b", payload={"value": 1})
    first.append_message(message)
    message.payload["value"] = 99
    copy = second.get_message(message.message_id)
    assert copy.payload["value"] == 1
    with pytest.raises(ValueError):
        second.append_message(copy)
    copy.payload["value"] = 3
    assert second.get_message(message.message_id).payload["value"] == 1


def test_mcp_permissions_gate_real_operations(tmp_path):
    handlers = ContextOSToolHandlers(DatabaseManager(tmp_path / "data"), permissions={"memory_read": True}, workspace_root=tmp_path)
    with pytest.raises(PermissionError):
        handlers.init_project("p", "P")
    with pytest.raises(PermissionError):
        handlers.begin_stage_transaction("p", "s", str(tmp_path))


def test_audit_persists_across_service_restart(tmp_path):
    ContextOSCommandService(tmp_path).execute("version")
    events = ContextOSCommandService(tmp_path).execute("audit").data["events"]
    assert any(e["command"] == "version" for e in events)


def test_budget_does_not_count_unloaded_archives(tmp_path):
    service = ContextOSCommandService(tmp_path)
    service.execute("init", {"project_id": "p"})
    before = service.execute("budget", {"project_id": "p"}).data["used_tokens"]
    (tmp_path / "projects/p/archive/huge.jsonl").write_text("x" * 100000)
    after = service.execute("budget", {"project_id": "p"}).data["used_tokens"]
    assert before == after


def test_index_failure_does_not_report_failed_persistence(memory, monkeypatch):
    db, _, _ = memory
    handlers = ContextOSToolHandlers(db)
    def fail(*args):
        raise RuntimeError("embedding runtime unavailable")
    monkeypatch.setattr(handlers.hybrid_engine, "index_fact", fail)
    result = handlers.record_fact("p", "needle stored")
    assert result["success"] and result["semantic_indexed"] is False
    assert handlers.hybrid_search("p", "needle", mode="fts")["results"]


def test_unknown_validation_rule_fails_closed():
    from contextos.orchestrator.models import TaskContract
    from contextos.orchestrator.native_controller import NativeExecutionController
    task = TaskContract(task_id="t", execution_id="e", objective="test", validation_rules=[{"rule": "unknown"}])
    result = NativeExecutionController().execute_task(task, lambda _: {"value": 1})
    assert not result["success"]


def test_bootstrap_custom_root_and_no_editor_mutation(tmp_path, monkeypatch):
    from contextos.bootstrap.engine import BootstrapEngine
    engine = BootstrapEngine(root_dir=tmp_path / "custom")
    def forbidden(*args, **kwargs):
        raise AssertionError("Unrequested editor configuration")
    monkeypatch.setattr(engine.adapter_manager, "install_all", forbidden)
    assert engine.run().success
    assert (tmp_path / "custom/manifest.json").is_file()


def test_bad_editor_json_is_preserved(tmp_path):
    from contextos.integrations.cursor import CursorAdapter
    config = tmp_path / "mcp.json"
    config.write_text("{bad json")
    result = CursorAdapter(config_path=config).install()
    assert not result["success"]
    assert config.read_text() == "{bad json"


def test_archive_tail_deletion_detected_against_sqlite(memory):
    db, chat, _ = memory
    chat.record_message("p", "c", "user", "one")
    chat.record_message("p", "c", "assistant", "two")
    archive = chat.archive.get_archive_path("p", "c")
    archive.write_text(archive.read_text().splitlines()[0] + "\n")
    assert not ContextOSToolHandlers(db).verify_integrity("p", "c")["valid"]


def test_migration_duplicate_sequences_preserves_history_on_failure(tmp_path):
    import sqlite3
    db = DatabaseManager(tmp_path)
    with db.get_project_connection("p") as conn:
        conn.executescript(Path("skill/migrations/001_initial_schema.sql").read_text())
        conn.execute("INSERT INTO schema_version(version) VALUES (1)")
        conn.execute("INSERT INTO projects(project_id,project_name) VALUES ('p','P')")
        conn.execute("INSERT INTO chats(chat_id,project_id,title) VALUES ('c','p','C')")
        for identifier in ["a", "b"]:
            conn.execute("INSERT INTO messages(message_id,chat_id,sequence_number,role,content) VALUES (?, 'c', 1, 'user', 'kept')", (identifier,))
        conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            MigrationRunner(db).apply_migrations(conn)
        assert conn.execute("SELECT COUNT(*) FROM messages WHERE sequence_number=1").fetchone()[0] == 2
        assert conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] == 1
