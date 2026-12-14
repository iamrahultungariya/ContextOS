"""ContextOS Execution Planner & Mode Intelligence.

Plans tasks according to Quick / Deep / Long execution contracts.
Enforces that native single-agent execution is selected and subagents remain strictly unauthorized.
"""

from __future__ import annotations

import uuid
from typing import List, Optional
from .models import TaskContract, TaskStatus, ExecutionAuthority


class ExecutionPlanner:
    def detect_mode(self, request: str) -> str:
        req_lower = request.lower()
        if any(w in req_lower for w in ["migrate", "entire", "large", "staged", "lifecycle"]):
            return "long"
        if any(w in req_lower for w in ["what", "how to", "typo", "version", "status", "quick", "explain"]):
            return "quick"
        return "deep"

    def plan(self, request: str, mode: Optional[str] = None) -> List[TaskContract]:
        exec_mode = mode.lower() if mode else self.detect_mode(request)
        if exec_mode not in {"quick", "deep", "long"}:
            raise ValueError("Unknown execution mode")
        exec_id = f"exec-{uuid.uuid4().hex[:8]}"

        authority = ExecutionAuthority(native_execution=True, subagents_authorized=False)

        if exec_mode == "quick":
            return [
                TaskContract(
                    task_id=f"task-1-{uuid.uuid4().hex[:6]}",
                    execution_id=exec_id,
                    objective=request,
                    status=TaskStatus.PENDING,
                    execution_mode="quick",
                    execution_authority=authority,
                    dependencies=[],
                    expected_outputs=["direct_result"],
                    validation_rules=[{"rule": "non_empty_output"}]
                )
            ]

        if exec_mode == "long":
            t1_id = f"task-1-{uuid.uuid4().hex[:6]}"
            t2_id = f"task-2-{uuid.uuid4().hex[:6]}"
            t3_id = f"task-3-{uuid.uuid4().hex[:6]}"
            return [
                TaskContract(
                    task_id=t1_id,
                    execution_id=exec_id,
                    objective=f"Analyze and stage: {request}",
                    status=TaskStatus.PENDING,
                    execution_mode="long",
                    execution_authority=authority,
                    dependencies=[],
                    expected_outputs=["stage_analysis"],
                    validation_rules=[{"rule": "stage_analysis_complete"}],
                    checkpoint_id=f"cp-1-{uuid.uuid4().hex[:6]}"
                ),
                TaskContract(
                    task_id=t2_id,
                    execution_id=exec_id,
                    objective=f"Execute staged changes: {request}",
                    status=TaskStatus.PENDING,
                    execution_mode="long",
                    execution_authority=authority,
                    dependencies=[t1_id],
                    expected_outputs=["execution_output"],
                    validation_rules=[{"rule": "changes_verified"}],
                    checkpoint_id=f"cp-2-{uuid.uuid4().hex[:6]}"
                ),
                TaskContract(
                    task_id=t3_id,
                    execution_id=exec_id,
                    objective=f"Verify and finalize: {request}",
                    status=TaskStatus.PENDING,
                    execution_mode="long",
                    execution_authority=authority,
                    dependencies=[t2_id],
                    expected_outputs=["final_verification"],
                    validation_rules=[{"rule": "verification_clean"}],
                    checkpoint_id=f"cp-3-{uuid.uuid4().hex[:6]}"
                ),
            ]

        # Default: Deep mode
        t1_id = f"task-1-{uuid.uuid4().hex[:6]}"
        t2_id = f"task-2-{uuid.uuid4().hex[:6]}"
        return [
            TaskContract(
                task_id=t1_id,
                execution_id=exec_id,
                objective=f"Retrieve context and prepare plan for: {request}",
                status=TaskStatus.PENDING,
                execution_mode="deep",
                execution_authority=authority,
                dependencies=[],
                expected_outputs=["context_plan"],
                validation_rules=[{"rule": "context_valid"}]
            ),
            TaskContract(
                task_id=t2_id,
                execution_id=exec_id,
                objective=f"Execute and validate: {request}",
                status=TaskStatus.PENDING,
                execution_mode="deep",
                execution_authority=authority,
                dependencies=[t1_id],
                expected_outputs=["execution_result"],
                validation_rules=[{"rule": "result_valid"}]
            ),
        ]
