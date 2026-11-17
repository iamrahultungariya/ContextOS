"""
ContextOS Sequential Execution Engine
Enforces single-model sequential stage execution, dependency tracking, and completion validation.
Zero subagents permitted.
"""

import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
from contextos.models.enums import TaskStatus
from contextos.storage.db import DatabaseManager

class SequentialExecutionEngine:
    """Manages sequential execution of decomposed tasks without subagents."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def initialize_task_plan(
        self,
        project_id: str,
        chat_id: str,
        task_id: str,
        objective: str,
        stages: List[Dict[str, Any]],
    ) -> None:
        """Initialize a master task plan with ordered stages and dependencies."""
        now = time.time()
        self.db_manager.ensure_project_directories(project_id)

        plan_data = {
            "task_id": task_id,
            "objective": objective,
            "stages": [
                {
                    "stage_id": s["stage_id"],
                    "name": s.get("name", s["stage_id"]),
                    "dependencies": s.get("dependencies", []),
                    "status": TaskStatus.READY.value if not s.get("dependencies") else TaskStatus.PENDING.value,
                    "evidence": None,
                }
                for s in stages
            ],
        }

        with self.db_manager.get_project_connection(project_id) as conn:
            # Ensure parent project exists
            conn.execute(
                """
                INSERT OR IGNORE INTO projects (project_id, project_name, created_at, updated_at, status)
                VALUES (?, ?, ?, ?, 'active');
                """,
                (project_id, project_id, now, now),
            )

            conn.execute(
                """
                INSERT INTO task_states (
                    task_id, project_id, chat_id, objective, execution_mode,
                    status, priority, plan_reference, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'long_horizon', 'running', 1, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    objective = excluded.objective,
                    plan_reference = excluded.plan_reference,
                    updated_at = excluded.updated_at;
                """,
                (task_id, project_id, chat_id, objective, json.dumps(plan_data), now, now),
            )
            conn.commit()

    def get_task_plan(self, project_id: str, task_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve the task plan data."""
        with self.db_manager.get_project_connection(project_id) as conn:
            row = conn.execute(
                "SELECT plan_reference FROM task_states WHERE task_id = ? AND project_id = ?;",
                (task_id, project_id),
            ).fetchone()
            if row and row["plan_reference"]:
                return json.loads(row["plan_reference"])
        return None

    def get_next_eligible_stage(
        self, project_id: str, task_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Finds the next stage whose dependencies are all completed and status is ready or pending.
        """
        plan = self.get_task_plan(project_id, task_id)
        if not plan:
            return None

        stages = plan.get("stages", [])
        completed_stage_ids = {
            s["stage_id"] for s in stages if s["status"] == TaskStatus.COMPLETED.value
        }

        for stage in stages:
            if stage["status"] in (TaskStatus.PENDING.value, TaskStatus.READY.value):
                deps = set(stage.get("dependencies", []))
                if deps.issubset(completed_stage_ids):
                    return stage
        return None

    def mark_stage_completed(
        self,
        project_id: str,
        task_id: str,
        stage_id: str,
        evidence: str,
    ) -> None:
        """Mark a stage completed with verification evidence."""
        if not evidence.strip():
            raise ValueError(
                f"Cannot mark stage {stage_id} completed without verification evidence."
            )

        plan = self.get_task_plan(project_id, task_id)
        if not plan:
            raise ValueError(f"Task {task_id} not found.")

        stages = plan.get("stages", [])
        found = False
        for s in stages:
            if s["stage_id"] == stage_id:
                s["status"] = TaskStatus.COMPLETED.value
                s["evidence"] = evidence
                found = True
                break

        if not found:
            raise ValueError(f"Stage {stage_id} not found in task {task_id}.")

        # Check if subsequent stages become READY
        completed_stage_ids = {
            s["stage_id"] for s in stages if s["status"] == TaskStatus.COMPLETED.value
        }
        for s in stages:
            if s["status"] == TaskStatus.PENDING.value:
                if set(s.get("dependencies", [])).issubset(completed_stage_ids):
                    s["status"] = TaskStatus.READY.value

        all_completed = all(s["status"] == TaskStatus.COMPLETED.value for s in stages)
        now = time.time()

        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                """
                UPDATE task_states
                SET plan_reference = ?,
                    status = ?,
                    updated_at = ?
                WHERE task_id = ? AND project_id = ?;
                """,
                (
                    json.dumps(plan),
                    TaskStatus.COMPLETED.value if all_completed else TaskStatus.RUNNING.value,
                    now,
                    task_id,
                    project_id,
                ),
            )
            conn.commit()
