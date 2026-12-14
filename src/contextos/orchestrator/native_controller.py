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
            if action_fn is None:
                raise RuntimeError("No execution adapter configured; task was not executed")
            output = action_fn(task.inputs)
            if not isinstance(output, dict) or output.get("success") is False:
                raise ValueError("Executor returned invalid or unsuccessful output")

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

    def execute_read_only_tasks_parallel(
        self,
        tasks: list[TaskContract],
        action_fns: Optional[Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]]] = None,
        max_workers: int = 4,
    ) -> list[Dict[str, Any]]:
        """
        Executes purely read-only verification tasks concurrently via a thread pool.
        STRICT GUARANTEE: Does NOT spawn any subagents or external models.
        Maintains single-agent native execution authority with local process/thread concurrency.
        """
        from concurrent.futures import ThreadPoolExecutor

        # Ensure all tasks are marked as read-only / verification
        for t in tasks:
            is_read_only = t.inputs.get("read_only", False)
            if not is_read_only:
                raise ValueError(
                    f"Task '{t.task_id}' is not read-only; parallel execution rejected to prevent write race conditions."
                )

        action_fns = action_fns or {}

        def _run_single(task: TaskContract):
            fn = action_fns.get(task.task_id)
            return self.execute_task(task, action_fn=fn)

        with ThreadPoolExecutor(max_workers=min(max(len(tasks), 1), max_workers)) as executor:
            return list(executor.map(_run_single, tasks))

    def _validate_rules(self, rules: list, output: Dict[str, Any]) -> bool:
        for rule in rules:
            name = rule.get("rule", "")
            if name in ("positive_result", "must_be_positive"):
                value = output.get("value")
                if type(value) not in (int, float) or not value > 0:
                    return False
            elif name == "non_empty_output":
                if not output:
                    return False
            elif name in {"stage_analysis_complete", "changes_verified", "verification_clean", "context_valid", "result_valid"}:
                if output.get(name) is not True or not output.get("evidence"):
                    return False
            else:
                return False
        return True
