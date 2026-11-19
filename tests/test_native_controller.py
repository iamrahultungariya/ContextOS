import pytest

def test_native_controller_executes_and_validates():
    from contextos.orchestrator.native_controller import NativeExecutionController
    from contextos.orchestrator.models import TaskContract, TaskStatus

    controller = NativeExecutionController()
    task = TaskContract(
        task_id="t-val",
        execution_id="e-val",
        objective="Compute sum",
        validation_rules=[{"rule": "positive_result"}]
    )

    def success_action(inputs):
        return {"value": 42}

    res = controller.execute_task(task, action_fn=success_action)
    assert res["success"] is True
    assert task.status == TaskStatus.COMPLETED

    # Failing validation
    failing_task = TaskContract(
        task_id="t-fail",
        execution_id="e-val",
        objective="Compute sum",
        validation_rules=[{"rule": "must_be_positive"}]
    )
    def fail_action(inputs):
        return {"value": -5}

    res_fail = controller.execute_task(failing_task, action_fn=fail_action)
    assert res_fail["success"] is False
    assert failing_task.status in (TaskStatus.REJECTED, TaskStatus.FAILED)
