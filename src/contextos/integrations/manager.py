"""Adapter Manager for discovering and configuring AI environments."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
from .base import BaseAIAdapter
from .claude_desktop import ClaudeDesktopAdapter
from .cursor import CursorAdapter
from .claude_code import ClaudeCodeAdapter
from .antigravity import AntigravityAdapter
from .cli_adapter import CLIAdapter


class AdapterManager:
    def __init__(self, workspace_dir: Optional[Path] = None):
        self.workspace_dir = Path(workspace_dir) if workspace_dir else Path.cwd()
        self.adapters: Dict[str, BaseAIAdapter] = {
            "claude_desktop": ClaudeDesktopAdapter(),
            "cursor": CursorAdapter(workspace_dir=self.workspace_dir),
            "claude_code": ClaudeCodeAdapter(workspace_dir=self.workspace_dir),
            "antigravity": AntigravityAdapter(workspace_dir=self.workspace_dir),
            "cli": CLIAdapter(),
        }

    def detect_installed_platforms(self) -> List[str]:
        detected = []
        for name, adapter in self.adapters.items():
            if adapter.is_detected():
                detected.append(name)
        return detected

    def install_all(self, backup: bool = True) -> Dict[str, Any]:
        results = {}
        for name, adapter in self.adapters.items():
            try:
                results[name] = adapter.install(backup=backup)
            except Exception as e:
                results[name] = {"success": False, "error": str(e)}
        return results

    def verify_all(self) -> Dict[str, Any]:
        results = {}
        for name, adapter in self.adapters.items():
            results[name] = adapter.verify()
        return results
