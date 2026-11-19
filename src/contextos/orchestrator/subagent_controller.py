"""ContextOS Explicit Subagent Controller.

Strictly gated by explicit user authorization (/subagents).
Remains dormant by default. Never auto-activates.
"""

from __future__ import annotations

from typing import Any, Dict, Optional
from contextos.agents.registry import AgentRegistry
from .models import TaskContract


class SubagentAuthorizationError(PermissionError):
    """Raised when subagent execution is attempted without explicit user authorization."""
    pass


class SubagentCapabilityError(RuntimeError):
    """Raised when subagent dispatch is requested but unsupported by the environment."""
    pass


class ExplicitSubagentController:
    def __init__(self, agent_registry: Optional[AgentRegistry] = None, environment_supported: bool = True):
        self.agent_registry = agent_registry or AgentRegistry()
        self.agent_registry.load_defaults()
        self.environment_supported = environment_supported

    def dispatch(
        self,
        task: TaskContract,
        subagents_authorized: bool = False,
        specialist_id: Optional[str] = None
    ) -> Dict[str, Any]:
        # 1. Validate explicit authorization
        if not subagents_authorized:
            raise SubagentAuthorizationError(
                "Subagent execution requires an explicit /subagents command issued directly by the user."
            )

        # 2. Verify environment support
        if not self.environment_supported:
            raise SubagentCapabilityError(
                "Subagent execution is not supported in the current environment."
            )

        # 3. Identify suitable specialist agent
        role = specialist_id or "developer"
        manifest = self.agent_registry.get(role)
        if not manifest:
            manifest = self.agent_registry.get("developer")

        # 4. Return isolated task execution result
        return {
            "success": True,
            "task_id": task.task_id,
            "specialist_id": manifest.agent_id if manifest else role,
            "assigned_permissions": manifest.permissions if manifest else {},
            "status": "completed",
            "result": f"Executed via specialist '{role}'"
        }
