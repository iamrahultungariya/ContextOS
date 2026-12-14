import pytest

def test_central_orchestrator_end_to_end_native_flow(executor):
    from contextos.orchestrator.orchestrator import CentralOrchestrator
    from contextos.orchestrator.models import TaskStatus

    orch = CentralOrchestrator(executor=executor)
    result = orch.coordinate(request="Analyze system logs", mode="deep")
    assert result["success"] is True
    assert result["execution_authority"]["native_execution"] is True
    assert result["execution_authority"]["subagents_authorized"] is False
    assert len(result["completed_tasks"]) >= 1
    assert all(t.status == TaskStatus.COMPLETED for t in result["completed_tasks"])

def test_central_orchestrator_quick_mode(executor):
    from contextos.orchestrator.orchestrator import CentralOrchestrator
    from contextos.orchestrator.models import TaskStatus

    orch = CentralOrchestrator(executor=executor)
    res = orch.coordinate(request="What is the active version?", mode="quick")
    assert res["success"] is True
    assert len(res["completed_tasks"]) == 1
    assert res["completed_tasks"][0].status == TaskStatus.COMPLETED
