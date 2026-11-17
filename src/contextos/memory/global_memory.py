"""
ContextOS Global Memory Engine
Manages cross-project user preferences and stable global knowledge.
"""

import time
from typing import List, Optional
import uuid

from contextos.models.entities import GlobalKnowledge, GlobalPreference
from contextos.storage.db import DatabaseManager

class GlobalMemoryEngine:
    """Manages persistent preferences and global knowledge with explicit promotion."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def set_preference(self, key: str, value: str, description: str = "") -> GlobalPreference:
        """Set or update a global user preference."""
        pref_id = f"pref_{uuid.uuid4().hex[:12]}"
        now = time.time()

        with self.db_manager.get_global_connection() as conn:
            conn.execute(
                """
                INSERT INTO global_preferences (pref_id, key, value, description, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    description = excluded.description,
                    updated_at = excluded.updated_at;
                """,
                (pref_id, key, value, description, now),
            )
            conn.commit()

        return GlobalPreference(
            pref_id=pref_id,
            key=key,
            value=value,
            description=description,
            updated_at=now,
        )

    def get_preference(self, key: str) -> Optional[str]:
        """Get a preference value by key."""
        with self.db_manager.get_global_connection() as conn:
            row = conn.execute(
                "SELECT value FROM global_preferences WHERE key = ?;", (key,)
            ).fetchone()
            return row["value"] if row else None

    def list_preferences(self) -> List[GlobalPreference]:
        """List all global user preferences."""
        prefs: List[GlobalPreference] = []
        with self.db_manager.get_global_connection() as conn:
            rows = conn.execute("SELECT * FROM global_preferences ORDER BY key;").fetchall()
            for r in rows:
                prefs.append(
                    GlobalPreference(
                        pref_id=r["pref_id"],
                        key=r["key"],
                        value=r["value"],
                        description=r["description"] or "",
                        updated_at=r["updated_at"],
                    )
                )
        return prefs

    def add_knowledge(
        self, category: str, title: str, content: str, source: str = "user"
    ) -> str:
        """Add reusable global knowledge."""
        k_id = f"gknow_{uuid.uuid4().hex[:12]}"
        now = time.time()

        with self.db_manager.get_global_connection() as conn:
            conn.execute(
                """
                INSERT INTO global_knowledge (knowledge_id, category, title, content, source, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (k_id, category, title, content, source, now, now),
            )
            conn.commit()

        return k_id

    def list_knowledge(self, category: Optional[str] = None) -> List[GlobalKnowledge]:
        """List global knowledge, optionally filtered by category."""
        query = "SELECT * FROM global_knowledge"
        params = []
        if category:
            query += " WHERE category = ?"
            params.append(category)
        query += " ORDER BY updated_at DESC;"

        knowledge: List[GlobalKnowledge] = []
        with self.db_manager.get_global_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            for r in rows:
                knowledge.append(
                    GlobalKnowledge(
                        knowledge_id=r["knowledge_id"],
                        category=r["category"],
                        title=r["title"],
                        content=r["content"],
                        source=r["source"],
                        created_at=r["created_at"],
                        updated_at=r["updated_at"],
                    )
                )
        return knowledge
