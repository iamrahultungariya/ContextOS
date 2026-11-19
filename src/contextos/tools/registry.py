"""ContextOS Tool Registry.

Provides fast, in-memory machine-readable tool schemas, categorization,
side-effect tracking, timeout policies, and permissions.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional
from .models import ToolDeclaration, SideEffectType


class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, ToolDeclaration] = {}

    def register(self, tool: ToolDeclaration) -> None:
        self._tools[tool.tool_id] = tool

    def get(self, tool_id: str) -> Optional[ToolDeclaration]:
        return self._tools.get(tool_id)

    def list_tools(self, category: Optional[str] = None) -> List[ToolDeclaration]:
        if category:
            return [t for t in self._tools.values() if t.category == category]
        return list(self._tools.values())

    def load_defaults(self) -> None:
        default_file = Path(__file__).parent / "default_tools.json"
        if default_file.exists():
            self.load_from_file(default_file)

    def load_from_file(self, path: Path) -> None:
        content = path.read_text(encoding="utf-8")
        data = json.loads(content)
        for item in data.get("tools", []):
            tool = ToolDeclaration(**item)
            self.register(tool)
