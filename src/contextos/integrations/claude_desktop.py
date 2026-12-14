"""Claude Desktop AI Platform Adapter."""

from __future__ import annotations

from contextos.storage.files import atomic_write
import json
import os
import platform
import sys
from pathlib import Path
from typing import Any, Dict, Optional
from .base import BaseAIAdapter


class ClaudeDesktopAdapter(BaseAIAdapter):
    def __init__(self, config_path: Optional[Path] = None):
        super().__init__(name="claude_desktop", config_path=config_path)

    def _resolve_default_path(self) -> Path:
        if self.config_path:
            return self.config_path
        if platform.system() == "Windows":
            appdata = os.environ.get("APPDATA", "")
            return Path(appdata) / "Claude" / "claude_desktop_config.json"
        elif platform.system() == "Darwin":
            return Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
        else:
            return Path.home() / ".config" / "Claude" / "claude_desktop_config.json"

    def is_detected(self) -> bool:
        path = self._resolve_default_path()
        return path.exists() or path.parent.exists()

    def install(self, backup: bool = True) -> Dict[str, Any]:
        path = self._resolve_default_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            data: Dict[str, Any] = {}
            if path.exists():
                if backup:
                    self.create_backup(path)
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except Exception as exc:
                    raise ValueError("Invalid editor config; original preserved") from exc

            if not isinstance(data, dict) or ("mcpServers" in data and not isinstance(data["mcpServers"], dict)):
                raise ValueError("Invalid editor config shape; original preserved")
            data.setdefault("mcpServers", {})

            # Set ContextOS stdio server while strictly preserving existing servers
            data["mcpServers"]["contextos"] = {
                "command": sys.executable,
                "args": ["-m", "contextos.mcp.server"],
                "env": {"CONTEXTOS_ROOT": str(Path(getattr(self, "storage_root", None) or Path.cwd() / "contextos").resolve()), "CONTEXTOS_WORKSPACE": str(Path(getattr(self, "workspace_dir", Path.cwd())).resolve())}
            }

            atomic_write(path, json.dumps(data, indent=2))
            return {
                "success": True,
                "adapter": self.name,
                "config_path": str(path.resolve()),
                "status": "configured"
            }
        except Exception as e:
            return {
                "success": False,
                "adapter": self.name,
                "error": str(e)
            }

    def verify(self) -> Dict[str, Any]:
        path = self._resolve_default_path()
        if not path.exists():
            return {"configured": False, "reason": "Config file not found"}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            has_contextos = "contextos" in data.get("mcpServers", {})
            return {"configured": has_contextos, "config_path": str(path)}
        except Exception as e:
            return {"configured": False, "error": str(e)}
