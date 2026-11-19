import pytest
from pathlib import Path

def test_recovery_controller_safely_resumes(tmp_path: Path):
    from contextos.execution.durable_checkpoint import DurableCheckpointManager, DurableCheckpoint
    from contextos.execution.recovery_controller import RecoveryController

    cp_mgr = DurableCheckpointManager(storage_dir=tmp_path)
    cp = DurableCheckpoint(
        checkpoint_id="cp-rec-1",
        execution_id="exec-rec",
        task_id="task-rec",
        completed_stages=["extract_archive"],
        pending_stages=["process_data", "generate_report"],
        validated_outputs={"extract_archive": {"files": 5}},
        next_action="process_data"
    )
    cp_mgr.save_checkpoint(cp)

    rec_ctrl = RecoveryController(checkpoint_manager=cp_mgr)
    assert rec_ctrl.detect_interruption("exec-rec") is True

    recovery_state = rec_ctrl.recover("exec-rec")
    assert recovery_state["success"] is True
    assert recovery_state["resume_from_stage"] == "process_data"
    assert "extract_archive" in recovery_state["already_completed"]

def test_recovery_controller_rejects_tampered_checkpoint(tmp_path: Path):
    from contextos.execution.durable_checkpoint import DurableCheckpointManager, DurableCheckpoint
    from contextos.execution.recovery_controller import RecoveryController

    cp_mgr = DurableCheckpointManager(storage_dir=tmp_path)
    cp = DurableCheckpoint(
        checkpoint_id="cp-tamper",
        execution_id="exec-tamper",
        task_id="task-tamper",
        completed_stages=["stage_a"],
        pending_stages=["stage_b"],
        next_action="stage_b"
    )
    cp_file = cp_mgr.save_checkpoint(cp)

    # Manually tamper with file
    import json
    data = json.loads(cp_file.read_text(encoding="utf-8"))
    data["completed_stages"].append("fake_stage")
    cp_file.write_text(json.dumps(data), encoding="utf-8")

    rec_ctrl = RecoveryController(checkpoint_manager=cp_mgr)
    recovery_res = rec_ctrl.recover("exec-tamper")
    assert recovery_res["success"] is False
    assert "tamper" in recovery_res["error"].lower() or "integrity" in recovery_res["error"].lower()
