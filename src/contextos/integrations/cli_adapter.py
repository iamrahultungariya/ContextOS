"""CLI Platform Adapter for terminal and local scripts."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional
from .base import BaseAIAdapter


class CLIAdapter(BaseAIAdapter):
    def __init__(self):
        super().__init__(name="cli")

    def is_detected(self) -> bool:
        return True

    def install(self, backup: bool = True) -> Dict[str, Any]:
        return {
            "success": True,
            "adapter": self.name,
            "executable": "contextos",
            "python": sys.executable,
            "status": "ready"
        }

    def verify(self) -> Dict[str, Any]:
        return {"configured": True, "detected": True}
