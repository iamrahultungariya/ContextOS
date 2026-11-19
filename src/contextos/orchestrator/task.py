"""Task state machine and transition enforcement."""

from __future__ import annotations

from typing import Dict, Set
from .models import TaskContract, TaskStatus


class IllegalStateTransitionError(ValueError):
    """Raised when an illegal task state transition is attempted."""
    pass


class TaskStateController:
    # Allowed transitions graph
    ALLOWED_TRANSITIONS: Dict[TaskStatus, Set[TaskStatus]] = {
        TaskStatus.PENDING: {TaskStatus.PLANNED, TaskStatus.CANCELLED},
        TaskStatus.PLANNED: {TaskStatus.READY, TaskStatus.BLOCKED, TaskStatus.CANCELLED},
        TaskStatus.READY: {TaskStatus.RUNNING, TaskStatus.BLOCKED, TaskStatus.CANCELLED},
        TaskStatus.RUNNING: {
            TaskStatus.VALIDATING,
            TaskStatus.BLOCKED,
            TaskStatus.FAILED,
            TaskStatus.INTERRUPTED,
            TaskStatus.CANCELLED,
        },
        TaskStatus.BLOCKED: {TaskStatus.READY, TaskStatus.FAILED, TaskStatus.CANCELLED},
        TaskStatus.FAILED: {TaskStatus.READY, TaskStatus.CANCELLED},
        TaskStatus.VALIDATING: {TaskStatus.COMPLETED, TaskStatus.REJECTED, TaskStatus.FAILED},
        TaskStatus.REJECTED: {TaskStatus.READY, TaskStatus.FAILED, TaskStatus.CANCELLED},
        TaskStatus.INTERRUPTED: {TaskStatus.READY, TaskStatus.CANCELLED},
        TaskStatus.COMPLETED: set(),  # Terminal
        TaskStatus.CANCELLED: set(),  # Terminal
    }

    def __init__(self, task: TaskContract):
        self.task = task

    def transition(self, new_status: TaskStatus) -> None:
        allowed = self.ALLOWED_TRANSITIONS.get(self.task.status, set())
        if new_status not in allowed:
            raise IllegalStateTransitionError(
                f"Cannot transition task '{self.task.task_id}' from '{self.task.status.value}' to '{new_status.value}'. "
                f"Allowed transitions: {[s.value for s in allowed]}"
            )
        self.task.status = new_status
