"""Antigravity Agent Platform Adapter."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional
from .base import BaseAIAdapter


class AntigravityAdapter(BaseAIAdapter):
    def __init__(self, workspace_dir: Optional[Path] = None):
        super().__init__(name="antigravity")
        self.workspace_dir = Path(workspace_dir) if workspace_dir else Path.cwd()

    def is_detected(self) -> bool:
        # Detected if running inside Antigravity session or config dir exists
        home = Path.home()
        antigravity_dir = home / ".gemini" / "antigravity"
        return antigravity_dir.exists() or "ANTIGRAVITY_APP_DATA" in sys.argv

    def install(self, backup: bool = True) -> Dict[str, Any]:
        # Generates local MCP server descriptor if directory is present
        return {
            "success": False,
            "adapter": self.name,
            "transport": "stdio",
            "command": f"{sys.executable} -m contextos.mcp.server",
            "status": "manual_setup_required"
        }

    def verify(self) -> Dict[str, Any]:
        return {"configured": False, "detected": self.is_detected()}
