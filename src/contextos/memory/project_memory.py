"""
ContextOS Project Memory Engine
Shared source of truth for an entire project across all conversations.
"""

import time
from typing import List, Optional
import uuid

from contextos.models.entities import Decision, Project, ProjectFact
from contextos.models.enums import MemoryCategory, SourceType, VerificationStatus
from contextos.storage.db import DatabaseManager

class ProjectMemoryEngine:
    """Manages cross-chat persistent facts, requirements, architecture, and decisions."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def register_project(
        self, project_id: str, project_name: str, description: str = ""
    ) -> Project:
        """Register or update a project record."""
        now = time.time()
        self.db_manager.ensure_project_directories(project_id)

        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                """
                INSERT INTO projects (project_id, project_name, description, created_at, updated_at, status)
                VALUES (?, ?, ?, ?, ?, 'active')
                ON CONFLICT(project_id) DO UPDATE SET
                    project_name = excluded.project_name,
                    description = excluded.description,
                    updated_at = excluded.updated_at;
                """,
                (project_id, project_name, description, now, now),
            )
            conn.commit()

        return Project(
            project_id=project_id,
            project_name=project_name,
            description=description,
            created_at=now,
            updated_at=now,
            status="active",
        )

    def record_fact(
        self,
        project_id: str,
        content: str,
        category: str = MemoryCategory.GENERAL.value,
        source_chat_id: Optional[str] = None,
        source_message_id: Optional[str] = None,
        source_type: SourceType = SourceType.OBSERVED_FACT,
        confidence: float = 1.0,
        verification_status: VerificationStatus = VerificationStatus.VERIFIED,
    ) -> ProjectFact:
        """Record a verified or observed project fact."""
        fact_id = f"fact_{uuid.uuid4().hex[:12]}"
        now = time.time()

        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                """
                INSERT INTO project_facts (
                    fact_id, project_id, category, content, source_chat_id,
                    source_message_id, source_type, confidence, verification_status,
                    version, created_at, updated_at, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, 'active');
                """,
                (
                    fact_id,
                    project_id,
                    category,
                    content,
                    source_chat_id,
                    source_message_id,
                    source_type.value if hasattr(source_type, "value") else str(source_type),
                    confidence,
                    verification_status.value if hasattr(verification_status, "value") else str(verification_status),
                    now,
                    now,
                ),
            )
            conn.commit()

        return ProjectFact(
            fact_id=fact_id,
            project_id=project_id,
            category=category,
            content=content,
            source_chat_id=source_chat_id,
            source_message_id=source_message_id,
            source_type=source_type,
            confidence=confidence,
            verification_status=verification_status,
            version=1,
            created_at=now,
            updated_at=now,
            status="active",
        )

    def get_fact(self, project_id: str, fact_id: str) -> Optional[ProjectFact]:
        """Retrieve a specific fact by ID."""
        with self.db_manager.get_project_connection(project_id) as conn:
            r = conn.execute(
                "SELECT * FROM project_facts WHERE fact_id = ? AND project_id = ?;",
                (fact_id, project_id),
            ).fetchone()
            if not r:
                return None
            return ProjectFact(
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

    def list_facts(
        self,
        project_id: str,
        category: Optional[str] = None,
        status: str = "active",
        limit: Optional[int] = None,
    ) -> List[ProjectFact]:
        """List project facts, filtered by category and active status."""
        query = "SELECT * FROM project_facts WHERE project_id = ? AND status = ?"
        params = [project_id, status]
        if category:
            query += " AND category = ?"
            params.append(category)
        query += " ORDER BY confidence DESC, updated_at DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(max(0, int(limit)))

        facts: List[ProjectFact] = []
        with self.db_manager.get_project_connection(project_id) as conn:
            rows = conn.execute(query, params).fetchall()
            for r in rows:
                facts.append(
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

        return facts

    def record_decision(
        self,
        project_id: str,
        decision: str,
        rationale: str,
        chat_id: Optional[str] = None,
        source_reference: Optional[str] = None,
        supersedes_decision_id: Optional[str] = None,
    ) -> Decision:
        """Record an architectural or technical decision."""
        dec_id = f"dec_{uuid.uuid4().hex[:12]}"
        now = time.time()

        with self.db_manager.get_project_connection(project_id) as conn:
            # If superseding an earlier decision, mark earlier decision superseded
            if supersedes_decision_id:
                conn.execute(
                    "UPDATE decisions SET status = 'superseded' WHERE decision_id = ? AND project_id = ?;",
                    (supersedes_decision_id, project_id),
                )

            conn.execute(
                """
                INSERT INTO decisions (
                    decision_id, project_id, chat_id, decision, rationale,
                    source_reference, status, supersedes_decision_id, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?);
                """,
                (
                    dec_id,
                    project_id,
                    chat_id,
                    decision,
                    rationale,
                    source_reference,
                    supersedes_decision_id,
                    now,
                ),
            )
            conn.commit()

        return Decision(
            decision_id=dec_id,
            project_id=project_id,
            chat_id=chat_id or "",
            decision=decision,
            rationale=rationale,
            source_reference=source_reference,
            status="active",
            supersedes_decision_id=supersedes_decision_id,
            timestamp=now,
        )

    def list_decisions(
        self, project_id: str, status: str = "active", limit: Optional[int] = None
    ) -> List[Decision]:
        """List decisions for a project."""
        query = "SELECT * FROM decisions WHERE project_id = ?"
        params = [project_id]
        if status != "all":
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY timestamp DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(max(0, int(limit)))

        decisions: List[Decision] = []
        with self.db_manager.get_project_connection(project_id) as conn:
            rows = conn.execute(query, params).fetchall()
            for r in rows:
                decisions.append(
                    Decision(
                        decision_id=r["decision_id"],
                        project_id=r["project_id"],
                        chat_id=r["chat_id"] or "",
                        decision=r["decision"],
                        rationale=r["rationale"],
                        source_reference=r["source_reference"],
                        status=r["status"],
                        supersedes_decision_id=r["supersedes_decision_id"],
                        timestamp=r["timestamp"],
                    )
                )

        return decisions
