"""
ContextOS Progressive Context Manager
Orchestrates 6-stage progressive context escalation and budget enforcement.
"""

from typing import Any, Dict, List, Optional
from contextos.context.budget import ContextBudget
from contextos.context.pruner import DeterministicPruner
from contextos.memory.chat_memory import ChatMemoryEngine
from contextos.memory.global_memory import GlobalMemoryEngine
from contextos.memory.project_memory import ProjectMemoryEngine
from contextos.retrieval.hybrid import HybridRetrievalEngine
from contextos.storage.db import DatabaseManager

class ContextManager:
    """Selects, loads, and shapes working context progressively according to Stages 1-6."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        chat_engine: Optional[ChatMemoryEngine] = None,
        project_engine: Optional[ProjectMemoryEngine] = None,
        global_engine: Optional[GlobalMemoryEngine] = None,
        hybrid_engine: Optional[HybridRetrievalEngine] = None,
    ):
        self.db_manager = db_manager
        self.chat_engine = chat_engine or ChatMemoryEngine(db_manager)
        self.project_engine = project_engine or ProjectMemoryEngine(db_manager)
        self.global_engine = global_engine or GlobalMemoryEngine(db_manager)
        self.hybrid_engine = hybrid_engine or HybridRetrievalEngine(db_manager)

    def build_working_context(
        self,
        project_id: str,
        chat_id: str,
        stage: int = 1,
        query: Optional[str] = None,
        max_tokens: int = 32000,
    ) -> Dict[str, Any]:
        """
        Progressively assembles working context up to the specified stage:
        Stage 1: Current conversation.
        Stage 2: Current chat summary and active state.
        Stage 3: Project overview and relevant project facts.
        Stage 4: Related chat retrieval.
        Stage 5: Original messages, files, and supporting evidence.
        Stage 6: Global memory, only when relevant.
        """
        context: Dict[str, Any] = {
            "project_id": project_id,
            "chat_id": chat_id,
            "stage": stage,
        }

        # Stage 1: Current conversation
        messages = self.chat_engine.get_messages(project_id, chat_id, limit=100, latest=True)
        context["messages"] = [m.model_dump() for m in messages]

        # Stage 2: Chat summary and active state
        if stage >= 2:
            chat_memories = self.chat_engine.list_chat_memories(project_id, chat_id)
            context["chat_memories"] = [m.model_dump() for m in chat_memories]

            # Active task state & checkpoint
            with self.db_manager.get_project_connection(project_id) as conn:
                task_row = conn.execute(
                    "SELECT * FROM task_states WHERE chat_id = ? ORDER BY updated_at DESC LIMIT 1;",
                    (chat_id,),
                ).fetchone()
                if task_row:
                    context["active_task"] = dict(task_row)

                cp_row = conn.execute(
                    "SELECT * FROM task_checkpoints WHERE chat_id = ? ORDER BY created_at DESC LIMIT 1;",
                    (chat_id,),
                ).fetchone()
                if cp_row:
                    context["latest_checkpoint"] = dict(cp_row)

        # Stage 3: Project overview and relevant project facts
        if stage >= 3:
            facts = self.project_engine.list_facts(project_id, limit=100)
            context["project_facts"] = [f.model_dump() for f in facts]
            decisions = self.project_engine.list_decisions(project_id, limit=50)
            context["project_decisions"] = [d.model_dump() for d in decisions]

        # Stage 4: Related chat retrieval via hybrid search
        if stage >= 4 and query:
            search_results = self.hybrid_engine.search(project_id, query=query, top_k=5)
            context["related_retrieval"] = [r.model_dump() for r in search_results]

        # Stage 5: Original messages, files and supporting evidence
        if stage >= 5:
            with self.db_manager.get_project_connection(project_id) as conn:
                files = conn.execute(
                    "SELECT file_path, content_hash FROM file_index WHERE project_id = ? LIMIT 20;",
                    (project_id,),
                ).fetchall()
                context["indexed_files"] = [dict(f) for f in files]

        # Stage 6: Global memory
        if stage >= 6:
            prefs = self.global_engine.list_preferences()
            context["global_preferences"] = [p.model_dump() for p in prefs]

        # Apply deterministic pruner if needed
        pruner = DeterministicPruner(max_tokens=max_tokens)
        context = pruner.prune_context(context)

        return context
