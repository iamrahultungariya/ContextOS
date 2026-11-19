import pytest

def test_dependency_resolution_and_cycle_detection():
    from contextos.orchestrator.dependency import DependencyManager, DependencyCycleError
    from contextos.orchestrator.models import TaskContract, TaskStatus

    mgr = DependencyManager()
    t1 = TaskContract(task_id="t1", execution_id="e1", objective="Task 1", dependencies=[])
    t2 = TaskContract(task_id="t2", execution_id="e1", objective="Task 2", dependencies=["t1"])
    mgr.add_tasks([t1, t2])
    mgr.validate()

    ready = mgr.get_ready_tasks()
    assert len(ready) == 1
    assert ready[0].task_id == "t1"

    # Cycle detection
    cycle_mgr = DependencyManager()
    ca = TaskContract(task_id="ca", execution_id="e1", objective="A", dependencies=["cb"])
    cb = TaskContract(task_id="cb", execution_id="e1", objective="B", dependencies=["ca"])
    cycle_mgr.add_tasks([ca, cb])
    with pytest.raises(DependencyCycleError):
        cycle_mgr.validate()

def test_dependency_manager_execution_order():
    from contextos.orchestrator.dependency import DependencyManager
    from contextos.orchestrator.models import TaskContract, TaskStatus

    mgr = DependencyManager()
    t1 = TaskContract(task_id="t1", execution_id="e1", objective="1", dependencies=[])
    t2 = TaskContract(task_id="t2", execution_id="e1", objective="2", dependencies=["t1"])
    t3 = TaskContract(task_id="t3", execution_id="e1", objective="3", dependencies=["t2"])
    mgr.add_tasks([t3, t1, t2])
    order = [t.task_id for t in mgr.get_topological_order()]
    assert order == ["t1", "t2", "t3"]
