"""
ContextOS Memory Integrity Engine
Enforces contradiction detection, lineage tracking, supersession, and factual consistency.
"""

from pathlib import Path
import time
from typing import List, Optional
import uuid
from rapidfuzz import fuzz

from contextos.models.entities import MemoryRelation, ProjectFact
from contextos.models.enums import RelationType, SourceType, VerificationStatus
from contextos.storage.db import DatabaseManager

class MemoryIntegrityEngine:
    """Manages memory consistency, contradiction resolution, and lineage relations."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def supersede_fact(
        self,
        project_id: str,
        old_fact_id: str,
        new_content: str,
        source_chat_id: Optional[str] = None,
        reason: str = "",
    ) -> ProjectFact:
        """
        Supersedes an old fact with a new verified fact:
        1. Preserves old fact, marks it superseded with timestamp.
        2. Inserts new fact with incremented version.
        3. Creates a lineage link in memory_relations (supersedes).
        """
        now = time.time()
        new_fact_id = f"fact_{uuid.uuid4().hex[:12]}"
        relation_id = f"rel_{uuid.uuid4().hex[:12]}"

        with self.db_manager.get_project_connection(project_id) as conn:
            # 1. Fetch old fact
            old_row = conn.execute(
                "SELECT * FROM project_facts WHERE fact_id = ? AND project_id = ?;",
                (old_fact_id, project_id),
            ).fetchone()
            if not old_row:
                raise ValueError(f"Old fact {old_fact_id} not found in project {project_id}")

            old_category = old_row["category"]
            new_version = int(old_row["version"]) + 1

            # 2. Mark old fact superseded
            conn.execute(
                """
                UPDATE project_facts
                SET verification_status = 'superseded',
                    status = 'superseded',
                    updated_at = ?
                WHERE fact_id = ? AND project_id = ?;
                """,
                (now, old_fact_id, project_id),
            )

            # 3. Insert new fact
            conn.execute(
                """
                INSERT INTO project_facts (
                    fact_id, project_id, category, content, source_chat_id,
                    source_type, confidence, verification_status, version,
                    created_at, updated_at, status
                ) VALUES (?, ?, ?, ?, ?, 'verified_fact', 1.0, 'verified', ?, ?, ?, 'active');
                """,
                (
                    new_fact_id,
                    project_id,
                    old_category,
                    new_content,
                    source_chat_id,
                    new_version,
                    now,
                    now,
                ),
            )

            # 4. Link in memory_relations
            conn.execute(
                """
                INSERT INTO memory_relations (
                    relation_id, source_memory_id, target_memory_id, relation_type, confidence
                ) VALUES (?, ?, ?, 'supersedes', 1.0);
                """,
                (relation_id, new_fact_id, old_fact_id),
            )

            conn.commit()

        return ProjectFact(
            fact_id=new_fact_id,
            project_id=project_id,
            category=old_category,
            content=new_content,
            source_chat_id=source_chat_id,
            source_type=SourceType.VERIFIED_FACT,
            confidence=1.0,
            verification_status=VerificationStatus.VERIFIED,
            version=new_version,
            created_at=now,
            updated_at=now,
            status="active",
        )

    def detect_potential_contradictions(
        self, project_id: str, new_content: str, category: Optional[str] = None, threshold: float = 65.0
    ) -> List[ProjectFact]:
        """
        Scans active project facts in the same category for high semantic/lexical overlap
        that might contradict the new content.
        """
        query = "SELECT * FROM project_facts WHERE project_id = ? AND status = 'active'"
        params = [project_id]
        if category:
            query += " AND category = ?"
            params.append(category)

        candidates: List[ProjectFact] = []
        with self.db_manager.get_project_connection(project_id) as conn:
            rows = conn.execute(query, params).fetchall()
            for r in rows:
                ratio = fuzz.token_set_ratio(new_content, r["content"])
                if ratio >= threshold:
                    candidates.append(
                        ProjectFact(
                            fact_id=r["fact_id"],
                            project_id=r["project_id"],
                            category=r["category"],
                            content=r["content"],
                            source_chat_id=r["source_chat_id"],
                            source_message_id=r["source_message_id"],
                            source_type=SourceType(r["source_type"]),
                            confidence=r["confidence"],
                            verification_status=VerificationStatus(r["verification_status"]),
                            version=r["version"],
                            created_at=r["created_at"],
                            updated_at=r["updated_at"],
                            status=r["status"],
                        )
                    )

        return candidates

    def get_relations(self, project_id: str, memory_id: str) -> List[MemoryRelation]:
        """Get all memory relations originating from or targeting a specific memory ID."""
        relations: List[MemoryRelation] = []
        with self.db_manager.get_project_connection(project_id) as conn:
            rows = conn.execute(
                """
                SELECT * FROM memory_relations
                WHERE source_memory_id = ? OR target_memory_id = ?;
                """,
                (memory_id, memory_id),
            ).fetchall()
            for r in rows:
                relations.append(
                    MemoryRelation(
                        relation_id=r["relation_id"],
                        source_memory_id=r["source_memory_id"],
                        target_memory_id=r["target_memory_id"],
                        relation_type=RelationType(r["relation_type"]),
                        confidence=r["confidence"],
                    )
                )
        return relations
