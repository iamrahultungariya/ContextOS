import pytest
import json
from pathlib import Path

def test_claude_desktop_and_cursor_adapters(tmp_path: Path):
    from contextos.integrations.claude_desktop import ClaudeDesktopAdapter
    from contextos.integrations.cursor import CursorAdapter

    config_dir = tmp_path / "claude"
    config_dir.mkdir(parents=True)
    config_file = config_dir / "claude_desktop_config.json"
    config_file.write_text(json.dumps({"mcpServers": {"other_server": {"command": "node"}}}), encoding="utf-8")

    adapter = ClaudeDesktopAdapter(config_path=config_file)
    assert adapter.is_detected() is True

    result = adapter.install(backup=True)
    assert result["success"] is True
    assert (config_dir / "claude_desktop_config.json.bak").exists()

    updated = json.loads(config_file.read_text(encoding="utf-8"))
    assert "contextos" in updated["mcpServers"]
    assert "other_server" in updated["mcpServers"]  # Preserved existing third-party configuration!

    # Cursor adapter
    cursor_dir = tmp_path / ".cursor"
    cursor_dir.mkdir(parents=True)
    cursor_file = cursor_dir / "mcp.json"
    cursor_adapter = CursorAdapter(config_path=cursor_file)
    c_res = cursor_adapter.install(backup=True)
    assert c_res["success"] is True
    assert cursor_file.exists()

def test_adapter_manager_discovery_and_installation(tmp_path: Path):
    from contextos.integrations.manager import AdapterManager

    mgr = AdapterManager(workspace_dir=tmp_path)
    # Limit adapters to temporary configurations; never touch user editors.
    from contextos.integrations.cursor import CursorAdapter
    (tmp_path / ".cursor").mkdir()
    mgr.adapters = {"cursor": CursorAdapter(workspace_dir=tmp_path), "cli": mgr.adapters["cli"]}
    # Test installation when platforms not yet configured
    results = mgr.install_all(backup=True)
    assert isinstance(results, dict)
    assert "cursor" in results
    assert "cli" in results
