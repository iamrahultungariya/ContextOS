import pytest
from pathlib import Path

def test_command_service_orchestration_integration(tmp_path: Path, executor):
    from contextos.commands.service import ContextOSCommandService

    svc = ContextOSCommandService(root_dir=tmp_path, executor=executor)
    # Plan via orchestrator
    plan_res = svc.execute("plan", {"request": "Setup database caching", "mode": "deep"})
    assert plan_res.success is True
    assert "tasks" in plan_res.data
    assert len(plan_res.data["tasks"]) >= 2
    assert plan_res.data["execution_authority"]["native_execution"] is True
    assert plan_res.data["execution_authority"]["subagents_authorized"] is False

    # Execute via native orchestrator
    exec_res = svc.execute("execute", {"request": "Setup database caching", "mode": "deep"})
    assert exec_res.success is True
    assert exec_res.data["execution_authority"]["native_execution"] is True
    assert exec_res.data["execution_authority"]["subagents_authorized"] is False
    assert len(exec_res.data["completed_tasks"]) >= 2
    assert "cacp_message_id" in exec_res.data
