"""
ContextOS Chat Memory Engine
Manages chat-level conversation events, message sequences, and scoped working memory.
"""

from pathlib import Path
import time
import sqlite3
import logging
from typing import List, Optional
import uuid

from contextos.models.entities import Chat, ChatMemory, Message, compute_sha256
from contextos.models.enums import MemoryCategory
from contextos.storage.db import DatabaseManager
from contextos.storage.jsonl_archive import JSONLArchive
from contextos.storage.files import validate_id, file_lock

class ChatMemoryEngine:
    """Manages chat messages and chat-specific short/medium term memory."""

    def __init__(self, db_manager: DatabaseManager, archive: Optional[JSONLArchive] = None):
        self.db_manager = db_manager
        self.archive = archive or JSONLArchive(db_manager)

    def register_chat(self, project_id: str, chat_id: str, title: str = "Untitled Chat") -> Chat:
        """Register or update a chat session in the project database."""
        now = time.time()
        self.db_manager.ensure_project_directories(project_id)

        with self.db_manager.get_project_connection(project_id) as conn:
            # Ensure parent project exists for foreign key constraint
            conn.execute(
                """
                INSERT OR IGNORE INTO projects (project_id, project_name, created_at, updated_at, status)
                VALUES (?, ?, ?, ?, 'active');
                """,
                (project_id, project_id, now, now),
            )

            conn.execute(
                """
                INSERT INTO chats (chat_id, project_id, title, created_at, updated_at, status, summary_version)
                VALUES (?, ?, ?, ?, ?, 'active', 1)
                ON CONFLICT(chat_id) DO UPDATE SET
                    title = excluded.title,
                    updated_at = excluded.updated_at;
                """,
                (chat_id, project_id, title, now, now),
            )
            conn.commit()

        return Chat(
            chat_id=chat_id,
            project_id=project_id,
            title=title,
            created_at=now,
            updated_at=now,
            status="active",
            summary_version=1,
        )

    def record_message(
        self,
        project_id: str,
        chat_id: str,
        role: str,
        content: str,
        message_type: str = "text",
        content_reference: Optional[str] = None,
    ) -> Message:
        """
        Record a message with atomic sequence numbering, SHA-256 hash,
        and append to both SQLite and the JSONL event archive.
        """
        validate_id(chat_id)
        now = time.time()
        msg_id = f"msg_{uuid.uuid4().hex[:12]}"
        content_hash = compute_sha256(content)

        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute("BEGIN IMMEDIATE")
            # Serialize sequence allocation with the insertion.
            cursor = conn.cursor()
            cursor.execute(
                "SELECT COALESCE(MAX(sequence_number), 0) + 1 FROM messages WHERE chat_id = ?;",
                (chat_id,),
            )
            seq_num = cursor.fetchone()[0]

            cursor.execute(
                """
                INSERT INTO messages (
                    message_id, chat_id, sequence_number, role, content,
                    content_reference, content_hash, timestamp, message_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    msg_id,
                    chat_id,
                    seq_num,
                    role,
                    content,
                    content_reference,
                    content_hash,
                    now,
                    message_type,
                ),
            )
            conn.execute("INSERT INTO archive_outbox (message_id, chat_id) VALUES (?, ?)", (msg_id, chat_id))
            conn.commit()

        msg = Message(
            message_id=msg_id,
            chat_id=chat_id,
            sequence_number=seq_num,
            role=role,
            content=content,
            content_reference=content_reference,
            content_hash=content_hash,
            timestamp=now,
            message_type=message_type,
        )

        # Write to append-only JSONL archive
        # SQLite is authoritative. A failed archive export remains in the durable
        # outbox for retry, so callers do not duplicate an already committed message.
        try:
            self.flush_archive(project_id, chat_id)
        except (OSError, ValueError, sqlite3.Error) as exc:
            logging.getLogger(__name__).warning("Archive export pending for %s: %s", msg.message_id, exc)
        return msg

    def flush_archive(self, project_id: str, chat_id: str) -> int:
        archive_path = self.archive.get_archive_path(project_id, chat_id)
        count = 0
        with file_lock(archive_path.with_suffix(".outbox.lock")):
            with self.db_manager.get_project_connection(project_id) as conn:
                rows = conn.execute("SELECT m.* FROM messages m JOIN archive_outbox o ON o.message_id=m.message_id WHERE m.chat_id=? ORDER BY m.sequence_number", (chat_id,)).fetchall()
            for row in rows:
                message = Message(**dict(row))
                self.archive.append_message(project_id, chat_id, message)
                with self.db_manager.get_project_connection(project_id) as conn:
                    conn.execute("DELETE FROM archive_outbox WHERE message_id=?", (message.message_id,))
                    conn.commit()
                count += 1
        return count

    def get_messages(
        self, project_id: str, chat_id: str, limit: Optional[int] = None, latest: bool = False
    ) -> List[Message]:
        """Fetch messages in sequence order from SQLite."""
        query = "SELECT * FROM messages WHERE chat_id = ? ORDER BY sequence_number ASC"
        params = [chat_id]
        if latest:
            query = "SELECT * FROM messages WHERE chat_id = ? ORDER BY sequence_number DESC"
        if limit:
            query += f" LIMIT {int(limit)}"

        messages: List[Message] = []
        with self.db_manager.get_project_connection(project_id) as conn:
            rows = conn.execute(query, params).fetchall()
            for r in rows:
                messages.append(
                    Message(
                        message_id=r["message_id"],
                        chat_id=r["chat_id"],
                        sequence_number=r["sequence_number"],
                        role=r["role"],
                        content=r["content"],
                        content_reference=r["content_reference"],
                        content_hash=r["content_hash"],
                        timestamp=r["timestamp"],
                        message_type=r["message_type"],
                    )
                )

        return list(reversed(messages)) if latest else messages

    def save_chat_memory(
        self,
        project_id: str,
        chat_id: str,
        content: str,
        category: str = MemoryCategory.GENERAL.value,
        source_message_id: Optional[str] = None,
        confidence: float = 1.0,
        importance: float = 0.5,
    ) -> ChatMemory:
        """Save a scoped chat memory item."""
        mem_id = f"cmem_{uuid.uuid4().hex[:12]}"
        now = time.time()

        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                """
                INSERT INTO chat_memory (
                    memory_id, chat_id, category, content, source_message_id,
                    confidence, importance, created_at, updated_at, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active');
                """,
                (
                    mem_id,
                    chat_id,
                    category,
                    content,
                    source_message_id,
                    confidence,
                    importance,
                    now,
                    now,
                ),
            )
            conn.commit()

        return ChatMemory(
            memory_id=mem_id,
            chat_id=chat_id,
            category=category,
            content=content,
            source_message_id=source_message_id,
            confidence=confidence,
            importance=importance,
            created_at=now,
            updated_at=now,
            status="active",
        )

    def list_chat_memories(
        self, project_id: str, chat_id: str, category: Optional[str] = None
    ) -> List[ChatMemory]:
        """List active memories for a chat, optionally filtered by category."""
        query = "SELECT * FROM chat_memory WHERE chat_id = ? AND status = 'active'"
        params = [chat_id]
        if category:
            query += " AND category = ?"
            params.append(category)
        query += " ORDER BY importance DESC, created_at DESC;"

        memories: List[ChatMemory] = []
        with self.db_manager.get_project_connection(project_id) as conn:
            rows = conn.execute(query, params).fetchall()
            for r in rows:
                memories.append(
                    ChatMemory(
                        memory_id=r["memory_id"],
                        chat_id=r["chat_id"],
                        category=r["category"],
                        content=r["content"],
                        source_message_id=r["source_message_id"],
                        confidence=r["confidence"],
                        importance=r["importance"],
                        created_at=r["created_at"],
                        updated_at=r["updated_at"],
                        status=r["status"],
                    )
                )

        return memories
