import pytest
from pathlib import Path

def test_command_service_unified_operations(tmp_path: Path):
    from contextos.commands.service import ContextOSCommandService

    svc = ContextOSCommandService(root_dir=tmp_path)
    # Test version
    ver_res = svc.execute("version", {})
    assert ver_res.success is True
    assert "2.0.0" in ver_res.data["version"]

    # Test init
    init_res = svc.execute("init", {"project_id": "demo-proj", "name": "Demo"})
    assert init_res.success is True
    assert init_res.data["project_id"] == "demo-proj"

    # Test tools discovery
    tools_res = svc.execute("tools", {})
    assert tools_res.success is True
    assert len(tools_res.data["tools"]) >= 1

    # Test agents discovery
    agents_res = svc.execute("agents", {})
    assert agents_res.success is True
    assert len(agents_res.data["agents"]) == 9

    # Test doctor health check
    doc_res = svc.execute("doctor", {})
    assert doc_res.success is True
    assert doc_res.data["verdict"] == "PASS"

def test_command_service_audit_and_unknown_command(tmp_path: Path):
    from contextos.commands.service import ContextOSCommandService

    svc = ContextOSCommandService(root_dir=tmp_path)
    unknown_res = svc.execute("non_existent_command", {})
    assert unknown_res.success is False
    assert "Unknown command" in unknown_res.error
    assert unknown_res.audit_event is not None
