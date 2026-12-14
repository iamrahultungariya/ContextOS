"""Cursor AI Editor Adapter."""

from __future__ import annotations

from contextos.storage.files import atomic_write
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional
from .base import BaseAIAdapter


class CursorAdapter(BaseAIAdapter):
    def __init__(self, config_path: Optional[Path] = None, workspace_dir: Optional[Path] = None):
        super().__init__(name="cursor", config_path=config_path)
        self.workspace_dir = Path(workspace_dir) if workspace_dir else Path.cwd()

    def _resolve_default_path(self) -> Path:
        if self.config_path:
            return self.config_path
        return self.workspace_dir / ".cursor" / "mcp.json"

    def is_detected(self) -> bool:
        path = self._resolve_default_path()
        return path.exists() or path.parent.exists() or (self.workspace_dir / ".cursor").exists()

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
