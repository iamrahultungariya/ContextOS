from .base import BaseAIAdapter
from .claude_desktop import ClaudeDesktopAdapter
from .cursor import CursorAdapter
from .claude_code import ClaudeCodeAdapter
from .antigravity import AntigravityAdapter
from .cli_adapter import CLIAdapter
from .manager import AdapterManager

__all__ = [
    "BaseAIAdapter",
    "ClaudeDesktopAdapter",
    "CursorAdapter",
    "ClaudeCodeAdapter",
    "AntigravityAdapter",
    "CLIAdapter",
    "AdapterManager",
]
