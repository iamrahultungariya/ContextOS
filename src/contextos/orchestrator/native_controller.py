"""ContextOS Native Execution Controller.

Executes tasks using the primary model's native single-agent capabilities.
Enforces step-by-step state machine transitions and intermediate output validation.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional
from .models import TaskContract, TaskStatus
from .task import TaskStateController


class NativeExecutionController:
    """Default execution controller for single-agent sequential work."""

    def execute_task(self, task: TaskContract, action_fn: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None) -> Dict[str, Any]:
        ctrl = TaskStateController(task)

        # Transition to PLANNED if PENDING
        if task.status == TaskStatus.PENDING:
            ctrl.transition(TaskStatus.PLANNED)

        # Transition to READY
        if task.status == TaskStatus.PLANNED:
            ctrl.transition(TaskStatus.READY)

        # Transition to RUNNING
        ctrl.transition(TaskStatus.RUNNING)

        try:
            output = action_fn(task.inputs) if action_fn else {"status": "executed", "objective": task.objective}

            # Transition to VALIDATING
            ctrl.transition(TaskStatus.VALIDATING)

            # Validate output against task rules
            validation_passed = self._validate_rules(task.validation_rules, output)

            if validation_passed:
                ctrl.transition(TaskStatus.COMPLETED)
                return {
                    "success": True,
                    "task_id": task.task_id,
                    "status": task.status.value,
                    "output": output
                }
            else:
                ctrl.transition(TaskStatus.REJECTED)
                return {
                    "success": False,
                    "task_id": task.task_id,
                    "status": task.status.value,
                    "error": "Validation rule check failed on task output"
                }
        except Exception as e:
            ctrl.transition(TaskStatus.FAILED)
            return {
                "success": False,
                "task_id": task.task_id,
                "status": task.status.value,
                "error": str(e)
            }

    def _validate_rules(self, rules: list, output: Dict[str, Any]) -> bool:
        if not rules:
            return True
        for r in rules:
            rule_name = r.get("rule", "")
            if rule_name in ("positive_result", "must_be_positive"):
                val = output.get("value", 0)
                if isinstance(val, (int, float)) and val <= 0:
                    return False
        return True
