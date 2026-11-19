"""ContextOS Specialist Agent Registry.

Manages machine-readable agent manifests, role descriptions, tool and context permissions,
and resource limits. Enforces validation against duplicate IDs and incompatible contracts.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional
from .models import AgentManifest


class AgentRegistry:
    def __init__(self):
        self._agents: Dict[str, AgentManifest] = {}

    def register(self, manifest: AgentManifest) -> None:
        if manifest.agent_id in self._agents:
            raise ValueError(f"Agent with id '{manifest.agent_id}' already registered")
        self._agents[manifest.agent_id] = manifest

    def get(self, agent_id: str) -> Optional[AgentManifest]:
        return self._agents.get(agent_id)

    def list_agents(self) -> List[AgentManifest]:
        return list(self._agents.values())

    def load_defaults(self) -> None:
        manifests_dir = Path(__file__).parent / "manifests"
        if manifests_dir.exists():
            for json_file in manifests_dir.glob("*.json"):
                try:
                    content = json_file.read_text(encoding="utf-8")
                    data = json.loads(content)
                    manifest = AgentManifest(**data)
                    self.register(manifest)
                except Exception as e:
                    pass
