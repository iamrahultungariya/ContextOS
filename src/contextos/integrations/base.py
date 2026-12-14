"""Base AI Platform Integration Adapter."""

from __future__ import annotations

import abc
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, Optional


class BaseAIAdapter(abc.ABC):
    """Abstract interface for AI environment and editor integrations."""

    def __init__(self, name: str, config_path: Optional[Path] = None):
        self.name = name
        self.config_path = config_path

    @abc.abstractmethod
    def is_detected(self) -> bool:
        """Checks if the target AI platform/editor exists in the current environment."""
        pass

    @abc.abstractmethod
    def install(self, backup: bool = True) -> Dict[str, Any]:
        """Configures the platform to connect to ContextOS."""
        pass

    @abc.abstractmethod
    def verify(self) -> Dict[str, Any]:
        """Verifies if the platform's configuration accurately connects to ContextOS."""
        pass

    def create_backup(self, target_path: Path) -> Optional[Path]:
        """Creates a .bak backup file if target exists."""
        if target_path.exists():
            backup_path = target_path.with_name(target_path.name + ".bak")
            if backup_path.exists():
                backup_path = target_path.with_name(target_path.name + "." + uuid.uuid4().hex + ".bak")
            shutil.copy2(target_path, backup_path)
            return backup_path
        return None
