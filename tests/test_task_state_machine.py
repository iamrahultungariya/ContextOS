import pytest

def test_task_contract_valid_lifecycle():
    from contextos.orchestrator.task import TaskStateController, IllegalStateTransitionError
    from contextos.orchestrator.models import TaskContract, TaskStatus

    task = TaskContract(
        task_id="t1",
        execution_id="e1",
        objective="Build parser"
    )
    ctrl = TaskStateController(task)
    assert task.status == TaskStatus.PENDING

    ctrl.transition(TaskStatus.PLANNED)
    ctrl.transition(TaskStatus.READY)
    ctrl.transition(TaskStatus.RUNNING)
    ctrl.transition(TaskStatus.VALIDATING)
    ctrl.transition(TaskStatus.COMPLETED)
    assert task.status == TaskStatus.COMPLETED

def test_task_contract_illegal_transition_rejected():
    from contextos.orchestrator.task import TaskStateController, IllegalStateTransitionError
    from contextos.orchestrator.models import TaskContract, TaskStatus

    task = TaskContract(task_id="t2", execution_id="e1", objective="Test")
    ctrl = TaskStateController(task)
    # Direct jump from PENDING to COMPLETED is forbidden
    with pytest.raises(IllegalStateTransitionError):
        ctrl.transition(TaskStatus.COMPLETED)

def test_task_contract_failure_and_blocked_transitions():
    from contextos.orchestrator.task import TaskStateController
    from contextos.orchestrator.models import TaskContract, TaskStatus

    task = TaskContract(task_id="t3", execution_id="e1", objective="Test Fail")
    ctrl = TaskStateController(task)
    ctrl.transition(TaskStatus.PLANNED)
    ctrl.transition(TaskStatus.READY)
    ctrl.transition(TaskStatus.RUNNING)
    ctrl.transition(TaskStatus.FAILED)
    assert task.status == TaskStatus.FAILED
