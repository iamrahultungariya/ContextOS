"""ContextOS Immutable Message Store.

Provides append-only persistence of CACP messages with supersession tracking.
Original messages are never overwritten.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional
from .protocol import CACPMessage


class ImmutableMessageStore:
    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = Path(storage_dir) if storage_dir else None
        self._messages: Dict[str, CACPMessage] = {}
        self._task_messages: Dict[str, List[str]] = {}
        self._active_results: Dict[str, str] = {}

        if self.storage_dir:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            self._log_file = self.storage_dir / "cacp_messages.jsonl"
        else:
            self._log_file = None

    def append_message(self, message: CACPMessage) -> None:
        if message.message_id in self._messages:
            raise ValueError(f"Message ID '{message.message_id}' already exists. Messages are immutable.")

        self._messages[message.message_id] = message

        if message.task_id not in self._task_messages:
            self._task_messages[message.task_id] = []
        self._task_messages[message.task_id].append(message.message_id)

        if message.message_type == "task_result":
            self._active_results[message.task_id] = message.message_id

        if self._log_file:
            with open(self._log_file, "a", encoding="utf-8") as f:
                f.write(message.model_dump_json() + "\n")

    def get_message(self, message_id: str) -> Optional[CACPMessage]:
        return self._messages.get(message_id)

    def get_task_messages(self, task_id: str) -> List[CACPMessage]:
        msg_ids = self._task_messages.get(task_id, [])
        return [self._messages[mid] for mid in msg_ids if mid in self._messages]

    def get_active_result(self, task_id: str) -> Optional[CACPMessage]:
        active_id = self._active_results.get(task_id)
        if active_id:
            return self._messages.get(active_id)
        return None
