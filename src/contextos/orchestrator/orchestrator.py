"""ContextOS Central Orchestrator.

The sole authority responsible for execution coordination:
1. Receives the user request.
2. Detects the requested execution mode (Quick / Deep / Long).
3. Discovers relevant ContextOS capabilities.
4. Generates an execution plan with strict task contracts.
5. Validates task dependencies and checks for cycles.
6. Executes through the default native execution controller.
7. Saves durable checkpoints across stages.
8. Validates intermediate results against acceptance rules.
9. Produces the final verified aggregated result.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional
from .models import TaskContract, TaskStatus, ExecutionAuthority
from .planner import ExecutionPlanner
from .dependency import DependencyManager
from .native_controller import NativeExecutionController
from contextos.execution.durable_checkpoint import DurableCheckpoint, DurableCheckpointManager


class CentralOrchestrator:
    def __init__(self, checkpoint_manager: Optional[DurableCheckpointManager] = None, executor=None):
        self.executor = executor
        self.planner = ExecutionPlanner()
        self.controller = NativeExecutionController()
        self.checkpoint_manager = checkpoint_manager

    def coordinate(
        self,
        request: str,
        mode: Optional[str] = None,
        execution_id: Optional[str] = None,
        project_id: str = "default-project"
    ) -> Dict[str, Any]:
        exec_id = execution_id or str(uuid.uuid4())

        # 1. Plan tasks
        tasks = self.planner.plan(request=request, mode=mode)

        # 2. Validate dependencies
        dep_mgr = DependencyManager()
        dep_mgr.add_tasks(tasks)
        ordered_tasks = dep_mgr.get_topological_order()

        completed_tasks: List[TaskContract] = []
        task_results: Dict[str, Any] = {}

        # 3. Execute tasks natively
        for i, task in enumerate(ordered_tasks):
            task.execution_id = exec_id
            task.inputs.update({"objective": task.objective, "request": request, "task_id": task.task_id, "execution_id": exec_id, "previous_outputs": dict(task_results)})
            res = self.controller.execute_task(task, action_fn=self.executor)
            if not res["success"]:
                return {
                    "success": False,
                    "execution_id": exec_id,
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

            # 4. Save durable checkpoint if checkpoint manager is active
            if self.checkpoint_manager:
                remaining = ordered_tasks[i + 1:]
                next_act = remaining[0].task_id if remaining else "complete"
                cp = DurableCheckpoint(
                    checkpoint_id=f"cp-{uuid.uuid4().hex}",
                    project_id=project_id,
                    execution_id=exec_id,
                    task_id=task.task_id,
                    completed_stages=[t.task_id for t in completed_tasks],
                    pending_stages=[t.task_id for t in remaining],
                    validated_outputs=task_results,
                    next_action=next_act
                )
                self.checkpoint_manager.save_checkpoint(cp)
                task.checkpoint_id = cp.checkpoint_id

        return {
            "success": True,
            "execution_id": exec_id,
            "request": request,
            "mode": mode or self.planner.detect_mode(request),
            "execution_authority": {
                "native_execution": True,
                "subagents_authorized": False
            },
            "completed_tasks": completed_tasks,
            "results": task_results
        }
