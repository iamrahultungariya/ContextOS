"""ContextOS Dependency Manager & Cycle Detection."""

from __future__ import annotations

from typing import Dict, List, Set
from .models import TaskContract, TaskStatus


class DependencyCycleError(ValueError):
    """Raised when a circular dependency is detected in the task execution graph."""
    pass


class DependencyManager:
    def __init__(self):
        self._tasks: Dict[str, TaskContract] = {}

    def add_task(self, task: TaskContract) -> None:
        self._tasks[task.task_id] = task

    def add_tasks(self, tasks: List[TaskContract]) -> None:
        for t in tasks:
            self.add_task(t)

    def validate(self) -> None:
        # Check all dependencies refer to known tasks or external prerequisites
        self.get_topological_order()

    def get_topological_order(self) -> List[TaskContract]:
        """Returns topological ordering using Kahn's algorithm or raises DependencyCycleError."""
        in_degree: Dict[str, int] = {t_id: 0 for t_id in self._tasks}
        graph: Dict[str, List[str]] = {t_id: [] for t_id in self._tasks}

        for t_id, task in self._tasks.items():
            for dep in task.dependencies:
                if dep in self._tasks:
                    graph[dep].append(t_id)
                    in_degree[t_id] += 1

        queue = [t_id for t_id, deg in in_degree.items() if deg == 0]
        ordered_ids: List[str] = []

        while queue:
            node = queue.pop(0)
            ordered_ids.append(node)
            for neighbor in graph[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if len(ordered_ids) < len(self._tasks):
            raise DependencyCycleError("Circular dependency detected in task plan graph")

        return [self._tasks[t_id] for t_id in ordered_ids]

    def get_ready_tasks(self) -> List[TaskContract]:
        """Returns tasks whose dependencies are completed and ready for execution."""
        ready = []
        for task in self._tasks.values():
            if task.status in (TaskStatus.PENDING, TaskStatus.PLANNED, TaskStatus.READY):
                # Check all dependencies are COMPLETED
                deps_satisfied = True
                for dep_id in task.dependencies:
                    dep_task = self._tasks.get(dep_id)
                    if not dep_task or dep_task.status != TaskStatus.COMPLETED:
                        deps_satisfied = False
                        break
                if deps_satisfied:
                    ready.append(task)
        return ready
