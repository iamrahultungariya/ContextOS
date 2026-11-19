"""ContextOS Central Orchestrator.

The sole authority responsible for execution coordination:
1. Receives the user request.
2. Detects the requested execution mode (Quick / Deep / Long).
3. Discovers relevant ContextOS capabilities.
4. Generates an execution plan with strict task contracts.
5. Validates task dependencies and checks for cycles.
6. Executes through the default native execution controller.
7. Validates intermediate results against acceptance rules.
8. Produces the final verified aggregated result.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from .models import TaskContract, TaskStatus, ExecutionAuthority
from .planner import ExecutionPlanner
from .dependency import DependencyManager
from .native_controller import NativeExecutionController


class CentralOrchestrator:
    def __init__(self):
        self.planner = ExecutionPlanner()
        self.controller = NativeExecutionController()

    def coordinate(self, request: str, mode: Optional[str] = None) -> Dict[str, Any]:
        # 1. Plan tasks
        tasks = self.planner.plan(request=request, mode=mode)

        # 2. Validate dependencies
        dep_mgr = DependencyManager()
        dep_mgr.add_tasks(tasks)
        ordered_tasks = dep_mgr.get_topological_order()

        completed_tasks: List[TaskContract] = []
        task_results: Dict[str, Any] = {}

        # 3. Execute tasks natively
        for task in ordered_tasks:
            res = self.controller.execute_task(task)
            if not res["success"]:
                return {
                    "success": False,
                    "error": res.get("error", "Task execution failed"),
                    "failed_task": task.task_id,
                    "completed_tasks": completed_tasks,
                    "execution_authority": {
                        "native_execution": True,
                        "subagents_authorized": False
                    }
                }
            completed_tasks.append(task)
            task_results[task.task_id] = res.get("output")

        return {
            "success": True,
            "request": request,
            "mode": mode or self.planner.detect_mode(request),
            "execution_authority": {
                "native_execution": True,
                "subagents_authorized": False
            },
            "completed_tasks": completed_tasks,
            "results": task_results
        }
