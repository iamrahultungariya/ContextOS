"""Command models and audit representations."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class CommandRequest(BaseModel):
    command: str
    params: Dict[str, Any] = Field(default_factory=dict)
    caller: str = "cli"  # cli | ai | internal
    is_direct_user_message: bool = True
    execution_id: Optional[str] = None


class CommandResponse(BaseModel):
    success: bool
    command: str
    data: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None
    audit_event: Optional[Dict[str, Any]] = None
