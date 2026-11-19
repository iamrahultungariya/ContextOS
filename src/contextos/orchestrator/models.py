"""Task contract and execution models."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    PENDING = "pending"
    PLANNED = "planned"
    READY = "ready"
    RUNNING = "running"
    BLOCKED = "blocked"
    FAILED = "failed"
    VALIDATING = "validating"
    REJECTED = "rejected"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


class ExecutionAuthority(BaseModel):
    native_execution: bool = True
    subagents_authorized: bool = False  # Strictly False by default throughout ContextOS


class TaskContract(BaseModel):
    task_id: str
    execution_id: str
    objective: str
    status: TaskStatus = TaskStatus.PENDING
    execution_mode: str = "deep"  # quick | deep | long
    execution_authority: ExecutionAuthority = Field(default_factory=ExecutionAuthority)
    dependencies: List[str] = Field(default_factory=list)
    inputs: Dict[str, Any] = Field(default_factory=dict)
    expected_outputs: List[str] = Field(default_factory=list)
    validation_rules: List[Dict[str, Any]] = Field(default_factory=list)
    checkpoint_id: Optional[str] = None
