"""ContextOS Capability Registry & Discovery Engine.

Maintains in-memory cached index of system capabilities and generates
compact discovery summaries (<500 chars) for token-efficient AI prompts.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional
from .models import Capability


class CapabilityRegistry:
    def __init__(self):
        self._capabilities: Dict[str, Capability] = {}

    def register(self, capability: Capability) -> None:
        self._capabilities[capability.id] = capability

    def get(self, capability_id: str) -> Optional[Capability]:
        return self._capabilities.get(capability_id)

    def list_capabilities(self) -> List[Capability]:
        return list(self._capabilities.values())

    def load_defaults(self) -> None:
        default_file = Path(__file__).parent / "default_capabilities.json"
        if default_file.exists():
            self.load_from_file(default_file)

    def load_from_file(self, path: Path) -> None:
        content = path.read_text(encoding="utf-8")
        data = json.loads(content)
        for item in data.get("capabilities", []):
            cap = Capability(**item)
            self.register(cap)

    def get_compact_summary(self) -> str:
        """Returns a compact summary for AI context injection (<500 chars)."""
        enabled_caps = [c.id for c in self._capabilities.values() if c.enabled]
        disabled_caps = [c.id for c in self._capabilities.values() if not c.enabled]
        summary = (
            f"ContextOS 2.0 Capabilities: Enabled=[{','.join(enabled_caps)}] | "
            f"Disabled=[{','.join(disabled_caps)}]. Execution requires a host adapter."
        )
        return summary
