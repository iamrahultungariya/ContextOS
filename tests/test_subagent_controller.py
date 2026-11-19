import pytest

def test_subagent_controller_authorization_gate():
    from contextos.orchestrator.subagent_controller import ExplicitSubagentController, SubagentAuthorizationError
    from contextos.orchestrator.models import TaskContract

    controller = ExplicitSubagentController()
    task = TaskContract(task_id="t-sub", execution_id="e-sub", objective="Heavy research")

    # Unauthorized dispatch must raise error
    with pytest.raises(SubagentAuthorizationError, match="explicit /subagents command"):
        controller.dispatch(task, subagents_authorized=False)

    # Authorized dispatch proceeds cleanly with specialist manifest
    res = controller.dispatch(task, subagents_authorized=True, specialist_id="researcher")
    assert res["success"] is True
    assert res["specialist_id"] == "researcher"
    assert res["assigned_permissions"]["filesystem_write"] is False  # Least privilege enforced

def test_subagent_controller_unsupported_environment():
    from contextos.orchestrator.subagent_controller import ExplicitSubagentController, SubagentCapabilityError
    from contextos.orchestrator.models import TaskContract

    controller = ExplicitSubagentController(environment_supported=False)
    task = TaskContract(task_id="t-sub2", execution_id="e-sub2", objective="Heavy research")

    with pytest.raises(SubagentCapabilityError, match="not supported in the current environment"):
        controller.dispatch(task, subagents_authorized=True)
