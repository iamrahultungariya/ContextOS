"""End-to-End integration test suite for ContextOS 2.0 subsystems."""

import pytest
from pathlib import Path
from contextos.commands.service import ContextOSCommandService
from contextos.execution.durable_checkpoint import DurableCheckpoint


def test_contextos2_end_to_end_subsystem_integration(tmp_path: Path, executor):
    svc = ContextOSCommandService(root_dir=tmp_path, executor=executor)

    # 1. Status query
    status = svc.execute("status", {})
    assert status.success is True
    assert status.data["version"] == "2.0.0"
    assert status.data["subagents_authorized"] is False

    # 2. Execution with durable checkpoint creation
    exec_res = svc.execute("execute", {"request": "Initialize and verify cache pipeline", "mode": "long"})
    assert exec_res.success is True
    assert "cacp_message_id" in exec_res.data
    assert exec_res.data["execution_authority"]["native_execution"] is True
    assert exec_res.data["execution_authority"]["subagents_authorized"] is False

    # Verify durable checkpoints were written to disk
    cp_dir = tmp_path / "checkpoints"
    assert cp_dir.exists()
    cp_files = list(cp_dir.glob("*.json"))
    assert len(cp_files) >= 1

    # 3. Create an interrupted checkpoint and resume it
    interrupted_cp = DurableCheckpoint(
        checkpoint_id="cp-int-001",
        execution_id="exec-interrupted-123",
        task_id="task-cache-build",
        completed_stages=["compile_assets"],
        pending_stages=["sync_cache", "verify_checksums"],
        validated_outputs={"compile_assets": {"output": "ok"}},
        next_action="sync_cache"
    )
    svc.checkpoint_manager.save_checkpoint(interrupted_cp)

    resume_res = svc.execute("resume", {"execution_id": "exec-interrupted-123", "project_id": "default-project"})
    assert resume_res.success is True
    assert resume_res.data["resume_from_stage"] == "sync_cache"
    assert "compile_assets" in resume_res.data["already_completed"]


def test_contextos2_subagent_explicit_authorization_integration(tmp_path: Path, executor):
    from contextos.orchestrator.subagent_controller import SubagentAuthorizationError

    svc = ContextOSCommandService(root_dir=tmp_path, executor=executor)

    # Subagents must fail closed without authorization
    with pytest.raises(SubagentAuthorizationError, match="explicit /subagents command"):
        svc.subagent_controller.dispatch(
            task=svc.orchestrator.planner.plan("Examine security logs", mode="deep")[0],
            subagents_authorized=False
        )

    # Authorization does not invent an absent specialist runtime.
    from contextos.orchestrator.subagent_controller import SubagentCapabilityError
    with pytest.raises(SubagentCapabilityError):
        svc.subagent_controller.dispatch(task=svc.orchestrator.planner.plan("Examine security logs")[0], subagents_authorized=True)
