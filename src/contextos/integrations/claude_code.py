"""Claude Code CLI Adapter."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Any, Dict, Optional
from .base import BaseAIAdapter


class ClaudeCodeAdapter(BaseAIAdapter):
    def __init__(self, workspace_dir: Optional[Path] = None):
        super().__init__(name="claude_code")
        self.workspace_dir = Path(workspace_dir) if workspace_dir else Path.cwd()

    def is_detected(self) -> bool:
        # Detect if claude executable exists in PATH
        return shutil.which("claude") is not None

    def install(self, backup: bool = True) -> Dict[str, Any]:
        return {
            "success": False,
            "adapter": self.name,
            "instruction": f"Run: claude mcp add contextos {sys.executable} -m contextos.mcp.server",
            "status": "manual_setup_required"
        }

    def verify(self) -> Dict[str, Any]:
        return {"configured": False, "detected": self.is_detected()}
