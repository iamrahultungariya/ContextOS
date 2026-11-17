"""
ContextOS Append-Only JSONL Event Archive
Preserves the complete, uncompressed raw conversation history with SHA-256 validation.
"""

import json
from pathlib import Path
from typing import List, Optional
from contextos.models.entities import Message, compute_sha256
from contextos.storage.db import DatabaseManager

class JSONLArchive:
    """Manages append-only JSONL files for conversation event archives."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def get_archive_path(self, project_id: str, chat_id: str) -> Path:
        """Return the path to the chat's archive JSONL file."""
        proj_dir = self.db_manager.ensure_project_directories(project_id)
        return proj_dir / "archive" / f"{chat_id}.jsonl"

    def append_message(self, project_id: str, chat_id: str, message: Message) -> None:
        """Append a message record to the chat's JSONL archive."""
        archive_path = self.get_archive_path(project_id, chat_id)
        if not message.content_hash and message.content:
            message.content_hash = compute_sha256(message.content)

        record = message.model_dump()
        line = json.dumps(record, ensure_ascii=False) + "\n"

        with open(archive_path, "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()

    def read_messages(
        self, project_id: str, chat_id: str, limit: Optional[int] = None, offset: int = 0
    ) -> List[Message]:
        """Read and deserialize messages from the JSONL archive."""
        archive_path = self.get_archive_path(project_id, chat_id)
        if not archive_path.exists():
            return []

        messages: List[Message] = []
        with open(archive_path, "r", encoding="utf-8") as f:
            for idx, line in enumerate(f):
                line = line.strip()
                if not line:
                    continue
                if idx < offset:
                    continue
                try:
                    data = json.loads(line)
                    messages.append(Message(**data))
                    if limit and len(messages) >= limit:
                        break
                except Exception:
                    continue

        return messages

    def verify_archive_integrity(self, project_id: str, chat_id: str) -> bool:
        """
        Verify that every entry is a valid Message, sequence numbers are strictly
        increasing, and content_hash matches the actual content.
        """
        archive_path = self.get_archive_path(project_id, chat_id)
        if not archive_path.exists():
            return True

        last_seq = 0
        with open(archive_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    # Check required fields
                    if "message_id" not in data or "sequence_number" not in data or "content" not in data:
                        return False

                    seq = data["sequence_number"]
                    if seq <= last_seq:
                        return False
                    last_seq = seq

                    expected_hash = compute_sha256(data["content"])
                    if data.get("content_hash") != expected_hash:
                        return False

                except Exception:
                    return False

        return True
