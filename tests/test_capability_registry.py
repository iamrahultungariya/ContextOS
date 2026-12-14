import pytest
from pathlib import Path

def test_capability_registry_load_and_compact_summary():
    from contextos.capabilities.registry import CapabilityRegistry
    from contextos.capabilities.models import Capability

    reg = CapabilityRegistry()
    reg.load_defaults()

    cap = reg.get("memory.search")
    assert cap is not None
    assert cap.enabled is True
    assert cap.interface == "internal"

    # Verify native execution requires an adapter, subagents explicitly disabled
    native_cap = reg.get("orchestration.native")
    assert native_cap is not None
    assert native_cap.enabled is False

    subagent_cap = reg.get("orchestration.subagents")
    assert subagent_cap is not None
    assert subagent_cap.enabled is False
    assert subagent_cap.activation == "explicit_user_command"

    # Compact summary for token efficiency
    summary = reg.get_compact_summary()
    assert isinstance(summary, str)
    assert len(summary) < 500  # Must be compact (<500 chars)
    assert "memory.search" in summary
    assert "orchestration.native" in summary

def test_capability_registry_caching_and_registration():
    from contextos.capabilities.registry import CapabilityRegistry
    from contextos.capabilities.models import Capability

    reg = CapabilityRegistry()
    new_cap = Capability(
        id="custom.analyzer",
        name="Custom Analyzer",
        description="Analyzes input code",
        enabled=True,
        interface="internal",
        input_schema="custom_in.v1",
        output_schema="custom_out.v1"
    )
    reg.register(new_cap)
    retrieved = reg.get("custom.analyzer")
    assert retrieved is not None
    assert retrieved.name == "Custom Analyzer"
    assert len(reg.list_capabilities()) == 1
