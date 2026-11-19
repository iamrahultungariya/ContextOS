"""Unit tests for ContextOS Security Permission Engine."""

import pytest
from contextos.agents.models import AgentManifest
from contextos.tools.models import SideEffectType, ToolDeclaration


def test_permission_engine_enforcement():
    from contextos.security.permissions import PermissionDeniedError, PermissionEngine

    engine = PermissionEngine()
    read_only_agent = AgentManifest(
        agent_id="researcher",
        display_name="Researcher",
        role="research",
        description="Read only",
        permissions={"memory_read": True, "filesystem_write": False},
    )
    write_tool = ToolDeclaration(
        tool_id="fs.write",
        name="Write file",
        description="write to disk",
        category="system",
        input_schema="in.v1",
        output_schema="out.v1",
        side_effect=SideEffectType.NON_IDEMPOTENT_WRITE,
        permissions={"filesystem_write": True},
    )

    with pytest.raises(PermissionDeniedError, match="lacks permission 'filesystem_write'"):
        engine.enforce_tool_access(agent=read_only_agent, tool=write_tool)


def test_permission_engine_granted_access():
    from contextos.security.permissions import PermissionEngine

    engine = PermissionEngine()
    dev_agent = AgentManifest(
        agent_id="developer",
        display_name="Developer",
        role="development",
        description="Write allowed",
        permissions={"memory_read": True, "memory_write": True, "filesystem_write": True},
    )
    write_tool = ToolDeclaration(
        tool_id="fs.write",
        name="Write file",
        description="write to disk",
        category="system",
        input_schema="in.v1",
        output_schema="out.v1",
        side_effect=SideEffectType.NON_IDEMPOTENT_WRITE,
        permissions={"filesystem_write": True},
    )

    assert engine.check_permission(dev_agent, "filesystem_write") is True
    assert engine.check_tool_access(agent=dev_agent, tool=write_tool) is True
    # Should not raise
    engine.enforce_tool_access(agent=dev_agent, tool=write_tool)


def test_permission_engine_fail_closed_defaults():
    from contextos.security.permissions import PermissionDeniedError, PermissionEngine

    engine = PermissionEngine()
    empty_agent = AgentManifest(
        agent_id="minimal",
        display_name="Minimal",
        role="minimal",
        description="No perms declared",
        permissions={},
    )
    network_tool = ToolDeclaration(
        tool_id="net.fetch",
        name="Fetch URL",
        description="read web",
        category="retrieval",
        input_schema="in.v1",
        output_schema="out.v1",
        permissions={"external_network": True},
    )

    # Missing permission fails closed
    assert engine.check_permission(empty_agent, "external_network") is False
    assert engine.check_tool_access(agent=empty_agent, tool=network_tool) is False
    with pytest.raises(PermissionDeniedError, match="lacks permission 'external_network'"):
        engine.enforce_tool_access(agent=empty_agent, tool=network_tool)
