"""ContextOS Security Permission Engine and Tool Access Gate."""

from typing import Any, Dict, Optional
from contextos.agents.models import AgentManifest
from contextos.tools.models import ToolDeclaration


class PermissionDeniedError(PermissionError):
    """Raised when an operation, tool, or capability violates security boundaries."""
    pass


class PermissionEngine:
    """Fail-closed security permission engine for ContextOS 2.0.
    
    Enforces least privilege access control for agents and tools across:
    - memory_read
    - memory_write
    - filesystem_write
    - external_network
    - subagents_dispatch
    """

    def check_permission(self, agent: AgentManifest, required_permission: str) -> bool:
        """Check whether an agent holds a specific permission.
        
        Fails closed: Any permission not explicitly set to True evaluates to False.
        """
        return agent.permissions.get(required_permission, False) is True

    def enforce_permission(self, agent: AgentManifest, required_permission: str) -> None:
        """Enforce that an agent holds a specific permission, raising PermissionDeniedError if not."""
        if not self.check_permission(agent, required_permission):
            raise PermissionDeniedError(
                f"Agent '{agent.agent_id}' lacks permission '{required_permission}'"
            )

    def check_tool_access(self, agent: AgentManifest, tool: ToolDeclaration) -> bool:
        """Check whether an agent is permitted to execute a specific tool."""
        for perm, required in tool.permissions.items():
            if required and not self.check_permission(agent, perm):
                return False
        return True

    def enforce_tool_access(self, agent: AgentManifest, tool: ToolDeclaration) -> None:
        """Enforce that an agent possesses all permissions required to invoke a tool."""
        for perm, required in tool.permissions.items():
            if required and not self.check_permission(agent, perm):
                raise PermissionDeniedError(
                    f"Agent '{agent.agent_id}' lacks permission '{perm}' required by tool '{tool.tool_id}'"
                )

    def enforce_subagent_dispatch(self, agent: AgentManifest, subagents_authorized: bool) -> None:
        """Enforce subagent dispatch constraints:
        1. Subagent execution MUST be explicitly authorized via /subagents.
        2. The calling agent MUST possess the 'subagents_dispatch' permission.
        """
        if not subagents_authorized:
            raise PermissionDeniedError(
                "Subagent dispatch unauthorized. Explicit user /subagents command required."
            )
        if not self.check_permission(agent, "subagents_dispatch"):
            raise PermissionDeniedError(
                f"Agent '{agent.agent_id}' lacks permission 'subagents_dispatch'"
            )


def requires(permission):
    """Enforce host-granted permissions at the MCP handler boundary."""
    from functools import wraps
    def decorate(function):
        @wraps(function)
        def guarded(self, *args, **kwargs):
            if self.permissions.get(permission) is not True:
                raise PermissionDeniedError(f"Host has not granted {permission}")
            return function(self, *args, **kwargs)
        return guarded
    return decorate
