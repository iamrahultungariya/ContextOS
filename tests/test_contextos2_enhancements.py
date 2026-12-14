"""Unit tests for ContextOS 2.0 performance and workflow enhancements:
- Auto-Context Loader (load-context)
- Real-Time Token Budget Monitor (budget)
- Safe Native Parallelism Gate
- Phase-Aware Checkpoint Batching
"""

import pytest
import time
from pathlib import Path
from contextos.commands.service import ContextOSCommandService
from contextos.orchestrator.models import TaskContract, TaskStatus
from contextos.orchestrator.native_controller import NativeExecutionController
from contextos.execution.durable_checkpoint import DurableCheckpointManager, CheckpointBatch


def test_auto_context_loader_generation(tmp_path: Path):
    svc = ContextOSCommandService(root_dir=tmp_path)
    svc.execute("init", {"project_id": "test-studio", "name": "Test Studio"})

    # Record an architectural decision and a fact
    svc.handlers.project_engine.record_decision(
        project_id="test-studio",
        decision="Use native WebCodecs with MP4box",
        rationale="Zero cloud dependency",
        supersedes_decision_id=None
    )
    svc.handlers.project_engine.record_fact(
        project_id="test-studio",
        content="Target output resolution is 1920x1080 at 30 FPS",
        category="specs"
    )

    resp = svc.execute("load-context", {"project_id": "test-studio"})
    assert resp.success is True
    data = resp.data
    assert data["project_id"] == "test-studio"
    assert data["decisions_count"] == 1
    assert data["facts_count"] == 1
    assert "ContextOS 2.0 Context Block" in data["context_block"]
    assert "Use native WebCodecs with MP4box" in data["context_block"]
    assert "1920x1080 at 30 FPS" in data["context_block"]
    assert "subagents_enabled = false" in data["context_block"]


def test_token_budget_monitor(tmp_path: Path):
    svc = ContextOSCommandService(root_dir=tmp_path)
    svc.execute("init", {"project_id": "test-budget", "name": "Test Budget"})

    resp = svc.execute("budget", {"project_id": "test-budget", "max_tokens": 200000})
    assert resp.success is True
    data = resp.data
    assert data["max_tokens"] == 200000
    assert "used_tokens" in data
    assert "band" in data
    assert "report" in data
    assert "Context Budget Report" in data["report"]
    assert "SAFE" in data["status"] or "NORMAL" in data["band"]


def test_safe_native_parallelism_gate():
    ctrl = NativeExecutionController()
    task1 = TaskContract(
        task_id="t-test",
        execution_id="e-test",
        objective="Run vitest suite",
        inputs={"read_only": True}
    )
    task2 = TaskContract(
        task_id="t-lint",
        execution_id="e-test",
        objective="Run type-check",
        inputs={"read_only": True}
    )

    # Both are read-only: should run concurrently without error
    results = ctrl.execute_read_only_tasks_parallel([task1, task2], action_fns={"t-test": lambda _: {"value": 1}, "t-lint": lambda _: {"value": 2}})
    assert len(results) == 2
    assert results[0]["success"] is True
    assert results[1]["success"] is True

    # Attempting to parallelize a non-read-only task must fail closed
    write_task = TaskContract(
        task_id="t-write",
        execution_id="e-test",
        objective="Write files to disk",
        inputs={"read_only": False}
    )
    with pytest.raises(ValueError, match="not read-only"):
        ctrl.execute_read_only_tasks_parallel([task1, write_task])


def test_checkpoint_batching(tmp_path: Path):
    mgr = DurableCheckpointManager(storage_dir=tmp_path / "checkpoints")
    batch = mgr.begin_batch(execution_id="exec-phase-3", task_id="task-animation-engine")

    batch.mark_stage_complete("keyframe_engine", output={"keyframes": 12})
    batch.mark_stage_complete("spring_physics", output={"springs": 4})
    batch.mark_stage_complete("bezier_editor", output={"bezier": True}, next_action="path_morphing")

    assert len(batch.completed_stages) == 3
    assert batch.next_action == "path_morphing"

    cp = mgr.flush_batch(batch)
    assert cp.execution_id == "exec-phase-3"
    assert len(cp.completed_stages) == 3
    assert cp.next_action == "path_morphing"
    assert mgr.verify_integrity(cp) is True

    # Verify checkpoint is on disk and reloadable
    loaded = mgr.load_checkpoint(cp.checkpoint_id)
    assert loaded is not None
    assert loaded.completed_stages == ["keyframe_engine", "spring_physics", "bezier_editor"]
