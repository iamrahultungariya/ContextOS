"""ContextOS Capability Models."""

from typing import List, Optional
from pydantic import BaseModel, Field


class Capability(BaseModel):
    id: str
    name: str
    description: str
    enabled: bool = True
    interface: str = "internal"  # internal | tool | mcp
    activation: str = "automatic"  # automatic | explicit_user_command
    input_schema: Optional[str] = None
    output_schema: Optional[str] = None
    dependencies: List[str] = Field(default_factory=list)
