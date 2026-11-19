"""ContextOS Tool Models and Declarations."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SideEffectType(str, Enum):
    READ_ONLY = "read_only"
    IDEMPOTENT_WRITE = "idempotent_write"
    NON_IDEMPOTENT_WRITE = "non_idempotent_write"


class ToolDeclaration(BaseModel):
    tool_id: str
    name: str
    description: str
    category: str  # retrieval | memory | execution | recovery | system
    input_schema: str
    output_schema: str
    side_effect: SideEffectType = SideEffectType.READ_ONLY
    timeout_ms: int = 5000
    retry_policy: Dict[str, Any] = Field(default_factory=lambda: {"max_retries": 3, "backoff": "exponential"})
    idempotent: bool = True
    permissions: Dict[str, bool] = Field(default_factory=dict)
    dependencies: List[str] = Field(default_factory=list)
    compatibility_version: str = "2.0.0"
