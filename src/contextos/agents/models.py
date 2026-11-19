"""ContextOS Agent Models and Capability Manifests."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AgentManifest(BaseModel):
    agent_id: str
    version: str = "1.0.0"
    display_name: str
    role: str
    description: str
    supported_task_types: List[str] = Field(default_factory=list)
    capabilities: List[str] = Field(default_factory=list)
    permissions: Dict[str, bool] = Field(default_factory=dict)
    input_schema: str = "task_input.v1"
    output_contract: str = "task_result.v1"
    enabled: bool = True
    resource_limits: Dict[str, Any] = Field(default_factory=lambda: {"max_steps": 25, "timeout_seconds": 300})
    protocol_compatibility: List[str] = Field(default_factory=lambda: ["CACP/1.0"])
