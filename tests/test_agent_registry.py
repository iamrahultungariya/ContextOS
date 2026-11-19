import pytest

def test_agent_registry_specialists():
    from contextos.agents.registry import AgentRegistry

    reg = AgentRegistry()
    reg.load_defaults()

    expected_agents = [
        "planner", "researcher", "architect", "developer",
        "debugger", "tester", "reviewer", "security", "documentation"
    ]
    manifests = reg.list_agents()
    manifest_ids = [m.agent_id for m in manifests]

    for expected in expected_agents:
        assert expected in manifest_ids
        agent = reg.get(expected)
        assert agent is not None
        assert agent.role is not None
        assert isinstance(agent.capabilities, list)
        assert isinstance(agent.permissions, dict)
        assert agent.enabled is True

    # Check researcher permissions (least privilege: read only)
    researcher = reg.get("researcher")
    assert researcher.permissions.get("memory_read") is True
    assert researcher.permissions.get("filesystem_write") is False

    # Check developer permissions (scoped filesystem write allowed)
    developer = reg.get("developer")
    assert developer.permissions.get("filesystem_write") is True

def test_agent_registry_duplicate_rejection():
    from contextos.agents.registry import AgentRegistry
    from contextos.agents.models import AgentManifest

    reg = AgentRegistry()
    agent1 = AgentManifest(
        agent_id="dup_agent",
        display_name="Duplicate Agent",
        role="test",
        description="testing duplicates"
    )
    reg.register(agent1)
    with pytest.raises(ValueError, match="already registered"):
        reg.register(agent1)
