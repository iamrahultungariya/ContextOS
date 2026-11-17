"""
ContextOS MCP Tool Handlers
Exposes secure, permission-controlled ContextOS operations.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from contextos.execution.checkpoint import CheckpointRecoveryEngine
from contextos.memory.chat_memory import ChatMemoryEngine
from contextos.memory.project_memory import ProjectMemoryEngine
from contextos.models.enums import SourceType, VerificationStatus
from contextos.retrieval.hybrid import HybridRetrievalEngine
from contextos.storage.backup import BackupManager
from contextos.storage.db import DatabaseManager
from contextos.storage.jsonl_archive import JSONLArchive
from contextos.storage.migrations import MigrationRunner
from contextos.storage.snapshots import SnapshotManager

class ContextOSToolHandlers:
    """Dispatches MCP tool requests to ContextOS engines with structured responses."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db_manager = db_manager or DatabaseManager()
        self.runner = MigrationRunner(self.db_manager)
        self.chat_engine = ChatMemoryEngine(self.db_manager)
        self.project_engine = ProjectMemoryEngine(self.db_manager)
        self.hybrid_engine = HybridRetrievalEngine(self.db_manager)
        self.checkpoint_engine = CheckpointRecoveryEngine(self.db_manager)
        self.snapshot_manager = SnapshotManager(self.db_manager)
        self.backup_manager = BackupManager(self.db_manager)
        self.archive = JSONLArchive(self.db_manager)

    def init_project(
        self, project_id: str, name: str, description: str = ""
    ) -> Dict[str, Any]:
        """Initialize a project workspace and database schema."""
        self.runner.initialize_project(project_id)
        proj = self.project_engine.register_project(project_id, name, description)
        return {"success": True, "project": proj.model_dump()}

    def register_chat(
        self, project_id: str, chat_id: str, title: str = "Untitled Chat"
    ) -> Dict[str, Any]:
        """Register a new conversation session under a project."""
        chat = self.chat_engine.register_chat(project_id, chat_id, title)
        return {"success": True, "chat": chat.model_dump()}

    def record_message(
        self,
        project_id: str,
        chat_id: str,
        role: str,
        content: str,
        message_type: str = "text",
    ) -> Dict[str, Any]:
        """Record a conversation event into SQLite and append-only JSONL archive."""
        msg = self.chat_engine.record_message(
            project_id=project_id,
            chat_id=chat_id,
            role=role,
            content=content,
            message_type=message_type,
        )
        # Also index into hybrid retrieval
        self.hybrid_engine.index_message(project_id, msg)
        return {"success": True, "message_id": msg.message_id, "sequence": msg.sequence_number}

    def record_fact(
        self,
        project_id: str,
        content: str,
        category: str = "general",
        source_type: str = "verified_fact",
        confidence: float = 1.0,
        source_chat_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record an observed or verified fact into shared project memory."""
        st = SourceType(source_type) if source_type in [e.value for e in SourceType] else SourceType.VERIFIED_FACT
        fact = self.project_engine.record_fact(
            project_id=project_id,
            content=content,
            category=category,
            source_type=st,
            confidence=confidence,
            source_chat_id=source_chat_id,
        )
        self.hybrid_engine.index_fact(project_id, fact)
        return {"success": True, "fact_id": fact.fact_id}

    def record_decision(
        self,
        project_id: str,
        chat_id: str,
        decision: str,
        rationale: str,
        supersedes_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record an architectural decision and update hybrid index."""
        dec = self.project_engine.record_decision(
            project_id=project_id,
            chat_id=chat_id,
            decision=decision,
            rationale=rationale,
            supersedes_decision_id=supersedes_id,
        )
        self.hybrid_engine.index_decision(project_id, dec)
        return {"success": True, "decision_id": dec.decision_id}

    def create_checkpoint(
        self,
        project_id: str,
        chat_id: str,
        task_id: str,
        stage_id: str,
        completed_items: List[str],
        pending_items: List[str],
        blockers: Optional[List[str]] = None,
        next_action: str = "",
        referenced_files: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create a recoverable task checkpoint."""
        cp = self.checkpoint_engine.create_checkpoint(
            project_id=project_id,
            chat_id=chat_id,
            task_id=task_id,
            stage_id=stage_id,
            completed_items=completed_items,
            pending_items=pending_items,
            blockers=blockers,
            next_action=next_action,
            referenced_files=referenced_files,
        )
        return {"success": True, "checkpoint_id": cp.checkpoint_id}

    def recover_checkpoint(
        self, project_id: str, chat_id: str
    ) -> Dict[str, Any]:
        """Recover state from the latest valid checkpoint."""
        return self.checkpoint_engine.recover_latest_checkpoint(project_id, chat_id)

    def hybrid_search(
        self,
        project_id: str,
        query: str,
        top_k: int = 10,
        mode: str = "hybrid",
    ) -> Dict[str, Any]:
        """Execute hybrid search combining FTS5 and sqlite-vec."""
        results = self.hybrid_engine.search(project_id, query, top_k=top_k, mode=mode)
        return {
            "query": query,
            "mode": mode,
            "results": [r.model_dump() for r in results],
        }

    def export_snapshot(
        self, project_id: str, chat_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate human-readable Markdown snapshot of project and/or chat."""
        proj_snap = self.snapshot_manager.generate_project_snapshot(project_id)
        chat_snap = None
        if chat_id:
            chat_snap = self.snapshot_manager.generate_chat_snapshot(project_id, chat_id)
        return {
            "success": True,
            "snapshot_file": str(chat_snap or proj_snap),
            "project_snapshot": str(proj_snap),
        }

    def verify_integrity(
        self, project_id: str, chat_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Check database integrity and JSONL archive checksums."""
        archive_valid = True
        if chat_id:
            archive_valid = self.archive.verify_archive_integrity(project_id, chat_id)

        db_valid = False
        with self.db_manager.get_project_connection(project_id) as conn:
            res = conn.execute("PRAGMA integrity_check;").fetchone()
            db_valid = bool(res and res[0] == "ok")

        return {
            "valid": bool(db_valid and archive_valid),
            "database_integrity": db_valid,
            "archive_integrity": archive_valid,
        }

    def create_backup(self, project_id: str) -> Dict[str, Any]:
        """Create an online SQLite backup of a project."""
        backup_path = self.backup_manager.backup_project(project_id)
        is_valid = self.backup_manager.verify_backup_integrity(backup_path)
        return {
            "success": is_valid,
            "backup_file": str(backup_path),
        }
