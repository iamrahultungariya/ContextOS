import pytest

def test_tool_registry_specifications():
    from contextos.tools.registry import ToolRegistry
    from contextos.tools.models import SideEffectType

    reg = ToolRegistry()
    reg.load_defaults()

    tool = reg.get("memory.search")
    assert tool is not None
    assert tool.category == "retrieval"
    assert tool.side_effect == SideEffectType.READ_ONLY
    assert tool.idempotent is True
    assert tool.timeout_ms > 0

    record_tool = reg.get("memory.record_fact")
    assert record_tool is not None
    assert record_tool.side_effect == SideEffectType.NON_IDEMPOTENT_WRITE

    # Test filtering by category
    retrieval_tools = reg.list_tools(category="retrieval")
    assert len(retrieval_tools) >= 1
    assert all(t.category == "retrieval" for t in retrieval_tools)

def test_tool_registry_custom_registration():
    from contextos.tools.registry import ToolRegistry
    from contextos.tools.models import ToolDeclaration, SideEffectType

    reg = ToolRegistry()
    tool = ToolDeclaration(
        tool_id="test.tool",
        name="Test Tool",
        description="Just a test",
        category="testing",
        input_schema="in.v1",
        output_schema="out.v1",
        side_effect=SideEffectType.READ_ONLY,
        timeout_ms=1000,
        idempotent=True
    )
    reg.register(tool)
    assert reg.get("test.tool") is not None
    assert len(reg.list_tools(category="testing")) == 1
