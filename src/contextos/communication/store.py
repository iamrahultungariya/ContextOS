"""Persistent message store with immutable copies and duplicate-ID protection.

SHA-256 detects corruption, not a malicious writer able to recompute hashes.
"""
from contextlib import nullcontext
import json
import os
from pathlib import Path
from .protocol import CACPMessage
from .integrity import IntegrityVerifier
from contextos.storage.files import file_lock

class ImmutableMessageStore:
    def __init__(self, storage_dir=None):
        self.storage_dir = Path(storage_dir) if storage_dir else None
        self._messages = {}
        self._task_messages = {}
        self._active_results = {}
        self._log_file = None
        self._offset = 0
        if self.storage_dir:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            self._log_file = self.storage_dir / "cacp_messages.jsonl"
            with self._lock():
                self._reload()

    def _lock(self):
        return file_lock(self.storage_dir / "cacp.lock") if self.storage_dir else nullcontext()

    def _index(self, message):
        if message.message_id in self._messages:
            raise ValueError("Duplicate message ID; messages are immutable")
        if not IntegrityVerifier.verify_message(message):
            raise ValueError("Message integrity verification failed")
        self._messages[message.message_id] = message.model_copy(deep=True)
        self._task_messages.setdefault(message.task_id, []).append(message.message_id)
        if message.message_type == "task_result":
            self._active_results[message.task_id] = message.message_id

    def _reload(self):
        if not self._log_file or not self._log_file.exists():
            return
        if self._log_file.stat().st_size < self._offset:
            raise ValueError("Message log was truncated")
        with self._log_file.open("rb") as stream:
            stream.seek(self._offset)
            for line in stream:
                data = json.loads(line)
                if not data.get("integrity"):
                    raise ValueError("Missing stored message integrity")
                self._index(CACPMessage(**data))
            self._offset = stream.tell()

    def append_message(self, message):
        snapshot = message.model_copy(deep=True)
        with self._lock():
            self._reload()
            if snapshot.message_id in self._messages:
                raise ValueError("Message already exists; messages are immutable")
            if not IntegrityVerifier.verify_message(snapshot):
                raise ValueError("Message integrity verification failed")
            if self._log_file:
                with self._log_file.open("ab") as stream:
                    stream.write((snapshot.model_dump_json() + "\n").encode())
                    stream.flush()
                    os.fsync(stream.fileno())
                    self._offset = stream.tell()
            self._index(snapshot)

    def get_message(self, message_id):
        with self._lock():
            self._reload()
            message = self._messages.get(message_id)
            return message.model_copy(deep=True) if message else None

    def get_task_messages(self, task_id):
        with self._lock():
            self._reload()
            return [self._messages[mid].model_copy(deep=True) for mid in self._task_messages.get(task_id, [])]

    def get_active_result(self, task_id):
        with self._lock():
            self._reload()
            message = self._messages.get(self._active_results.get(task_id))
            return message.model_copy(deep=True) if message else None
