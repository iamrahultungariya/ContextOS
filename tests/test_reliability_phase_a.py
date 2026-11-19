"""
Unit Tests for ContextOS Phase A Reliability Foundation (T2 Tasks):
1. Tool Payload Sanitizer
2. Transactional Workspace Rollback
3. Memory Staleness & Drift Engine
4. Fault-Tolerant Search Circuit Breaker
5. SQLite Concurrency & with_db_retry
6. Context Budget Governor
"""

from pathlib import Path
import sqlite3
import pytest

from contextos.context.sanitizer import ToolPayloadSanitizer
from contextos.context.governor import ContextBudgetGovernor, BudgetBand
from contextos.execution.transaction import StageTransactionManager
from contextos.memory.drift import MemoryDriftEngine
from contextos.retrieval.circuit_breaker import RetrievalCircuitBreaker, CircuitState
from contextos.retrieval.hybrid import HybridRetrievalEngine
from contextos.storage.db import DatabaseManager, with_db_retry


def test_tool_payload_sanitizer_normal_and_oversize(tmp_path: Path):
    sanitizer = ToolPayloadSanitizer(storage_root=tmp_path, max_tokens=50, max_bytes=200)

    # 1. Normal small output
    small_output = "Build succeeded in 0.4s. All 5 tests passed."
    res = sanitizer.sanitize("proj-1", "chat-1", "test_runner", small_output)
    assert not res.is_sanitized
    assert res.content == small_output
    assert res.attachment_path is None

    # 2. Oversize output with traceback
    large_output = (
        "Starting test runner...\n"
        "Collecting tests...\n"
        + ("Running unit test step...\n" * 50)
        + "Traceback (most recent call last):\n"
        "  File 'runner.py', line 42, in test_fn\n"
        "    assert x == 100\n"
        "AssertionError: 50 != 100\n"
        "FAILED tests/test_runner.py::test_fn\n"
        "1 failed, 49 passed in 4.2s\n"
    )
    res_large = sanitizer.sanitize("proj-1", "chat-1", "test_runner", large_output)
    assert res_large.is_sanitized
    assert res_large.attachment_path is not None
    assert Path(res_large.attachment_path).exists()
    assert "OUTPUT TRUNCATED" in res_large.content
    assert "AssertionError" in res_large.content


def test_stage_transaction_rollback(tmp_path: Path):
    storage_root = tmp_path / "contextos_data"
    workspace_root = tmp_path / "workspace"
    workspace_root.mkdir()

    # Pre-existing file
    file_a = workspace_root / "module_a.py"
    file_a.write_text("def fn(): return 'v1'", encoding="utf-8")

    file_b = workspace_root / "module_b.py"
    file_b.write_text("INITIAL_CONST = 10", encoding="utf-8")

    txn_mgr = StageTransactionManager(storage_root=storage_root)

    # Begin stage
    txn = txn_mgr.begin_stage("proj-test", "stage-1", workspace_root)
    assert txn.status == "ACTIVE"

    # Stage executes mutations:
    # 1. Modify file_a
    file_a.write_text("def fn(): return 'BROKEN_v2'", encoding="utf-8")
    # 2. Delete file_b
    file_b.unlink()
    # 3. Create new dirty file_c
    file_c = workspace_root / "module_c_dirty.py"
    file_c.write_text("# Unverified generated file", encoding="utf-8")

    assert file_a.read_text(encoding="utf-8") == "def fn(): return 'BROKEN_v2'"
    assert not file_b.exists()
    assert file_c.exists()

    # Rollback stage due to failed verification
    rollback_res = txn_mgr.rollback_stage(txn.transaction_id)
    assert rollback_res["status"] == "ROLLED_BACK"

    # Verify workspace restoration
    assert file_a.read_text(encoding="utf-8") == "def fn(): return 'v1'"
    assert file_b.exists()
    assert file_b.read_text(encoding="utf-8") == "INITIAL_CONST = 10"
    assert not file_c.exists()


def test_memory_drift_engine(tmp_path: Path):
    db_manager = DatabaseManager(root_dir=tmp_path)
    drift_engine = MemoryDriftEngine(db_manager)

    workspace = tmp_path / "code"
    workspace.mkdir()
    source_file = workspace / "config.py"
    source_file.write_text("PORT = 8080", encoding="utf-8")

    # Anchor memory to file
    anchor_info = drift_engine.anchor_memory(
        project_id="drift-proj",
        memory_id="mem-101",
        workspace_root=workspace,
        relative_file_path="config.py",
        symbol="PORT",
    )
    assert anchor_info["status"] == "VERIFIED"

    # 1. Check drift without changes -> VERIFIED
    reports = drift_engine.evaluate_drift("drift-proj", workspace, "mem-101")
    assert len(reports) == 1
    assert reports[0].status == "VERIFIED"
    assert reports[0].confidence_multiplier == 1.0

    # 2. Modify source file -> NEEDS_REVALIDATION
    source_file.write_text("PORT = 9090  # Changed port", encoding="utf-8")
    reports_mod = drift_engine.evaluate_drift("drift-proj", workspace, "mem-101")
    assert len(reports_mod) == 1
    assert reports_mod[0].status == "NEEDS_REVALIDATION"
    assert reports_mod[0].confidence_multiplier == 0.5

    # 3. Delete source file -> INVALIDATED
    source_file.unlink()
    reports_del = drift_engine.evaluate_drift("drift-proj", workspace, "mem-101")
    assert len(reports_del) == 1
    assert reports_del[0].status == "INVALIDATED"
    assert reports_del[0].confidence_multiplier == 0.1


def test_search_circuit_breaker(tmp_path: Path):
    db_manager = DatabaseManager(root_dir=tmp_path)
    hybrid_engine = HybridRetrievalEngine(db_manager)

    # Initialize project and insert dummy fact into SQLite
    db_manager.ensure_project_directories("cb-proj")
    with db_manager.get_project_connection("cb-proj") as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS project_facts (
                fact_id TEXT PRIMARY KEY,
                project_id TEXT,
                category TEXT,
                content TEXT
            );
            """
        )
        conn.execute(
            "INSERT INTO project_facts VALUES ('fact-1', 'cb-proj', 'architecture', 'Postgres connection pooling via PgBouncer');"
        )

    circuit_breaker = RetrievalCircuitBreaker(
        hybrid_engine,
        failure_threshold=2,
        recovery_timeout_sec=10.0,
    )

    # Force simulated vector failure by breaking search
    def mock_broken_search(*args, **kwargs):
        raise RuntimeError("ONNX Runtime vector engine crashed")

    hybrid_engine.search = mock_broken_search

    # Search should degrade to FTS5 / Fuzzy fallback without crashing
    res = circuit_breaker.search_resilient("cb-proj", "Postgres connection pooling", top_k=5)
    assert res["fidelity"] in ("fts_lexical_fallback", "fuzzy_fallback")
    assert circuit_breaker.consecutive_failures == 1

    # Second failure trips to OPEN
    res2 = circuit_breaker.search_resilient("cb-proj", "PgBouncer", top_k=5)
    assert circuit_breaker.state == CircuitState.OPEN
    assert res2["circuit_state"] == "OPEN"


def test_sqlite_concurrency_retry():
    call_counts = {"attempts": 0}

    @with_db_retry(max_retries=3, base_delay_ms=10, max_delay_ms=50)
    def flaky_db_operation():
        call_counts["attempts"] += 1
        if call_counts["attempts"] < 3:
            raise sqlite3.OperationalError("database is locked")
        return "SUCCESS"

    result = flaky_db_operation()
    assert result == "SUCCESS"
    assert call_counts["attempts"] == 3


def test_context_budget_governor():
    governor = ContextBudgetGovernor(default_max_tokens=1000)

    # 1. Normal band (>80% remaining -> <200 used)
    st_normal = governor.assess(current_tokens=100, max_tokens=1000)
    assert st_normal.band == BudgetBand.NORMAL
    assert st_normal.remaining_percent == 90.0

    # 2. Optimize band (60-80% remaining -> 200-400 used)
    st_opt = governor.assess(current_tokens=300, max_tokens=1000)
    assert st_opt.band == BudgetBand.OPTIMIZE

    # 3. Conserve band (40-60% remaining -> 400-600 used)
    st_conserve = governor.assess(current_tokens=500, max_tokens=1000)
    assert st_conserve.band == BudgetBand.CONSERVE

    # 4. Emergency band (<40% remaining -> >600 used)
    st_emerg = governor.assess(current_tokens=700, max_tokens=1000)
    assert st_emerg.band == BudgetBand.EMERGENCY

    # Govern payload
    context_payload = {
        "instructions": "Build feature X",
        "tool_logs": ["Verbose trace " * 20] * 5,
    }
    governed = governor.govern_context(context_payload, max_tokens=100)
    assert "_governor" in governed
    assert governed["_governor"]["band"] == BudgetBand.EMERGENCY.value
