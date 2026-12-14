import pytest
import time
from pathlib import Path

def test_mcp_tool_handlers_and_operations(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.mcp.tools import ContextOSToolHandlers

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    runner.initialize_all()

    handlers = ContextOSToolHandlers(db_manager=db_mgr, workspace_root=tmp_path, permissions={"memory_read": True, "memory_write": True, "filesystem_read": True, "filesystem_write": True})

    # 1. init_project
    init_res = handlers.init_project("proj-mcp-1", "MCP Demo Project", "Demo description")
    assert init_res["success"] is True

    # 2. register_chat
    chat_res = handlers.register_chat("proj-mcp-1", "chat-mcp-1", "Initial Planning")
    assert chat_res["success"] is True

    # 3. record_message
    msg_res = handlers.record_message("proj-mcp-1", "chat-mcp-1", "user", "Configure SQLite in WAL mode.")
    assert msg_res["success"] is True
    assert "message_id" in msg_res

    # 4. record_fact
    fact_res = handlers.record_fact("proj-mcp-1", "SQLite uses WAL mode and foreign keys", "architecture")
    assert fact_res["success"] is True
    assert "fact_id" in fact_res

    # 5. record_decision
    dec_res = handlers.record_decision(
        "proj-mcp-1",
        "chat-mcp-1",
        "Use stdio transport for MCP server",
        "Provides standard cross-platform MCP integration",
    )
    assert dec_res["success"] is True

    # 6. create_checkpoint
    chk_res = handlers.create_checkpoint(
        project_id="proj-mcp-1",
        chat_id="chat-mcp-1",
        task_id="task-1",
        stage_id="stage-1",
        completed_items=["init_project", "register_chat"],
        pending_items=["implement_mcp_server"],
        next_action="Run test suite",
    )
    assert chk_res["success"] is True
    assert "checkpoint_id" in chk_res

    # 7. recover_checkpoint
    rec_res = handlers.recover_checkpoint("proj-mcp-1", "chat-mcp-1")
    assert rec_res["recovered"] is True
    assert rec_res["next_action"] == "Run test suite"

    # 8. hybrid_search
    search_res = handlers.hybrid_search("proj-mcp-1", "SQLite WAL mode", top_k=5)
    assert len(search_res["results"]) >= 1

    # 9. export_snapshot
    snap_res = handlers.export_snapshot("proj-mcp-1", "chat-mcp-1")
    assert snap_res["success"] is True
    assert Path(snap_res["snapshot_file"]).exists()

    # 10. verify_integrity
    integ_res = handlers.verify_integrity("proj-mcp-1", "chat-mcp-1")
    assert integ_res["valid"] is True

    # 11. sanitize_tool_payload
    san_res = handlers.sanitize_tool_payload("proj-mcp-1", "chat-mcp-1", "pytest", "All 10 tests passed.")
    assert san_res["is_sanitized"] is False

    # 12. resilient_search
    res_search = handlers.resilient_search("proj-mcp-1", "SQLite WAL mode", top_k=5)
    assert "fidelity" in res_search
    assert len(res_search["results"]) >= 1

    # 13. begin, commit, rollback stage transactions
    workspace_dir = tmp_path / "workspace"
    workspace_dir.mkdir(exist_ok=True)
    stage_res = handlers.begin_stage_transaction("proj-mcp-1", "stage-1", str(workspace_dir))
    assert stage_res["status"] == "ACTIVE"
    commit_res = handlers.commit_stage_transaction(stage_res["transaction_id"])
    assert commit_res["status"] == "COMMITTED"
