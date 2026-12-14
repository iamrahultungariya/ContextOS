import pytest
import time
from pathlib import Path

def test_cognitive_controller_mode_selection():
    from contextos.execution.controller import CognitiveController
    from contextos.models.enums import ExecutionMode

    controller = CognitiveController()

    # Quick tasks prompt for user preference
    quick_res = controller.route_task("Fix a small typo in README.md")
    assert quick_res["mode"] == ExecutionMode.QUICK
    assert quick_res["requires_user_preference_prompt"] is True
    assert "A. Quick response" in quick_res["prompt_text"]

    # If user explicitly specified preference, do NOT re-prompt
    quick_pref = controller.route_task("Fix a small typo in README.md", user_preference="A")
    assert quick_pref["mode"] == ExecutionMode.QUICK
    assert quick_pref["requires_user_preference_prompt"] is False

    # Deep mode is automatically selected without prompt
    deep_res = controller.route_task("Design a multi-tier microservices architecture with distributed tracing")
    assert deep_res["mode"] == ExecutionMode.DEEP
    assert deep_res["requires_user_preference_prompt"] is False

    # Long-horizon mode is automatically selected for large projects
    long_res = controller.route_task("Implement the complete end-to-end e-commerce platform across 5 phases")
    assert long_res["mode"] == ExecutionMode.LONG_HORIZON
    assert long_res["requires_user_preference_prompt"] is False

def test_sequential_execution_engine_stage_lifecycle(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.execution.sequential import SequentialExecutionEngine
    from contextos.models.enums import TaskStatus

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    proj_id = "proj-seq-test"
    chat_id = "chat-seq-01"
    runner.initialize_project(proj_id)

    engine = SequentialExecutionEngine(db_manager=db_mgr)
    engine.initialize_task_plan(
        project_id=proj_id,
        chat_id=chat_id,
        task_id="task-master-1",
        objective="Implement Storage and Memory Layers",
        stages=[
            {"stage_id": "stage-1", "name": "Storage Setup", "dependencies": []},
            {"stage_id": "stage-2", "name": "Memory Layer", "dependencies": ["stage-1"]},
        ],
    )

    # Next eligible stage should be stage-1
    next_stage = engine.get_next_eligible_stage(proj_id, "task-master-1")
    assert next_stage["stage_id"] == "stage-1"

    # Complete stage 1 with evidence
    engine.mark_stage_completed(
        project_id=proj_id,
        task_id="task-master-1",
        stage_id="stage-1",
        evidence="SQLite DB and migrations verified with pytest",
    )

    # Next eligible stage should now be stage-2
    next_stage = engine.get_next_eligible_stage(proj_id, "task-master-1")
    assert next_stage["stage_id"] == "stage-2"

def test_checkpoint_and_recovery_engine(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.execution.checkpoint import CheckpointRecoveryEngine

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    proj_id = "proj-chk-test"
    chat_id = "chat-chk-01"
    runner.initialize_project(proj_id)

    chk_engine = CheckpointRecoveryEngine(db_manager=db_mgr)

    # Create dummy referenced file
    code_file = tmp_path / "app.py"
    code_file.write_text("print('ContextOS active')", encoding="utf-8")

    # Create Checkpoint
    cp = chk_engine.create_checkpoint(
        project_id=proj_id,
        chat_id=chat_id,
        task_id="task-rec-1",
        stage_id="stage-2",
        completed_items=["stage-1-db"],
        pending_items=["stage-2-api", "stage-3-ui"],
        blockers=[],
        next_action="Implement REST API routes",
        referenced_files=[str(code_file)],
    )

    assert cp.checkpoint_id is not None

    # Simulate process crash / session resumption
    recovery_result = chk_engine.recover_latest_checkpoint(proj_id, chat_id)
    assert recovery_result["recovered"] is True
    assert recovery_result["last_stage"] == "stage-2"
    assert recovery_result["next_action"] == "Implement REST API routes"
    assert "stage-1-db" in recovery_result["completed_items"]
    assert "stage-2-api" in recovery_result["earliest_incomplete_stage"]

def test_four_pass_verification_engine():
    from contextos.execution.verifier import VerificationEngine

    verifier = VerificationEngine()

    requirements = ["Enable WAL mode", "Support sqlite-vec", "Single model only"]
    implementation_details = {
        "requirement_evidence": {req: "Local adapter artifact" for req in requirements},
        "test_evidence": [{"command": "pytest", "exit_code": 0, "output": "3 passed"}],
        "review_evidence": {"consistency": "Reviewed SQLite configuration", "edge_cases": ["missing extension"], "passed": True},
        "wal_enabled": True,
        "sqlite_vec_support": True,
        "no_subagents": True,
        "test_results_pass": True,
        "architecture_consistent": True,
    }

    report = verifier.verify_deliverable(
        requirements=requirements,
        deliverable=implementation_details,
    )

    assert report.is_verified is True
    assert report.pass_results["pass_1_completeness"] is True
    assert report.pass_results["pass_2_accuracy"] is True
    assert report.pass_results["pass_3_consistency"] is True
    assert report.pass_results["pass_4_adversarial"] is True
