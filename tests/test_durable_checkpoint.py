import pytest
from pathlib import Path

def test_durable_checkpoint_integrity_and_persistence(tmp_path: Path):
    from contextos.execution.durable_checkpoint import DurableCheckpointManager, DurableCheckpoint

    mgr = DurableCheckpointManager(storage_dir=tmp_path)
    cp = DurableCheckpoint(
        checkpoint_id="cp-001",
        execution_id="exec-001",
        task_id="task-001",
        completed_stages=["stage_1", "stage_2"],
        pending_stages=["stage_3"],
        validated_outputs={"stage_1": {"ok": True}},
        next_action="run_stage_3"
    )
    saved_path = mgr.save_checkpoint(cp)
    assert saved_path.exists()
    assert cp.integrity_hash is not None

    loaded = mgr.load_checkpoint("cp-001")
    assert loaded is not None
    assert mgr.verify_integrity(loaded) is True

    # Tampered checkpoint must fail verification
    loaded.completed_stages.append("unvalidated_stage")
    assert mgr.verify_integrity(loaded) is False
