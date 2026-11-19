import pytest

def test_execution_planner_modes():
    from contextos.orchestrator.planner import ExecutionPlanner
    from contextos.orchestrator.models import TaskStatus

    planner = ExecutionPlanner()
    
    # Quick mode
    quick_plan = planner.plan(request="Fix typo in heading", mode="quick")
    assert len(quick_plan) == 1
    assert quick_plan[0].execution_authority.native_execution is True
    assert quick_plan[0].execution_authority.subagents_authorized is False
    assert quick_plan[0].execution_mode == "quick"

    # Deep mode
    deep_plan = planner.plan(request="Implement user authentication with JWT", mode="deep")
    assert len(deep_plan) >= 2
    assert all(t.execution_authority.subagents_authorized is False for t in deep_plan)
    assert all(t.execution_authority.native_execution is True for t in deep_plan)
    assert deep_plan[0].execution_mode == "deep"

    # Long mode
    long_plan = planner.plan(request="Migrate entire database schema and verify data integrity", mode="long")
    assert len(long_plan) >= 3
    assert any(t.checkpoint_id is not None for t in long_plan)

def test_execution_planner_automatic_mode_detection():
    from contextos.orchestrator.planner import ExecutionPlanner

    planner = ExecutionPlanner()
    mode_quick = planner.detect_mode("What is the current version?")
    assert mode_quick == "quick"

    mode_deep = planner.detect_mode("Design and implement resilient cache fallback")
    assert mode_deep in ("deep", "long")
