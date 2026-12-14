"""
ContextOS Hybrid Retrieval Engine
Coordinates FTS5 lexical matching, sqlite-vec semantic search, and provenance-weighted RRF fusion.
"""

import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from contextos.models.entities import Decision, Message, ProjectFact
from contextos.retrieval.embeddings import LocalEmbeddingService
from contextos.retrieval.fts import FTS5Searcher
from contextos.retrieval.vector import VectorSearcher
from contextos.storage.db import DatabaseManager

class SearchResult(BaseModel):
    id: str
    type: str  # fact, decision, message, memory
    category: str = "general"
    content: str
    score: float
    source_type: Optional[str] = None
    confidence: float = 1.0
    verification_status: Optional[str] = None

class HybridRetrievalEngine:
    """Combines structured, lexical (FTS5), and vector retrieval into unified ranked results."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        embedding_service: Optional[LocalEmbeddingService] = None,
        fts_weight: Optional[float] = None,
        vector_weight: Optional[float] = None,
        recency_weight: Optional[float] = None,
    ):
        self.db_manager = db_manager
        settings = db_manager.config.models
        self.embedding_service = embedding_service or LocalEmbeddingService(model_id=settings.embedding_model, dimensions=settings.embedding_dimensions, cache_dir=str(db_manager.indexes_dir))
        self.fts = FTS5Searcher(db_manager)
        self.vector = VectorSearcher(db_manager, self.embedding_service, dimensions=self.embedding_service.dimensions)
        self.fts_weight = settings.fts_weight if fts_weight is None else fts_weight
        self.vector_weight = settings.vector_weight if vector_weight is None else vector_weight
        self.recency_weight = settings.recency_weight if recency_weight is None else recency_weight

    def index_fact(self, project_id: str, fact: ProjectFact) -> None:
        """Index a fact in both lexical FTS5 and semantic sqlite-vec stores."""
        self.fts.index_fact(project_id, fact.fact_id, fact.category, fact.content)
        self.vector.index_item(project_id, fact.fact_id, f"{fact.category}: {fact.content}")

    def index_decision(self, project_id: str, decision: Decision) -> None:
        """Index a decision in both lexical FTS5 and semantic sqlite-vec stores."""
        text = f"{decision.decision} — {decision.rationale}"
        self.fts.index_decision(project_id, decision.decision_id, decision.decision, decision.rationale)
        self.vector.index_item(project_id, decision.decision_id, text)

    def index_message(self, project_id: str, message: Message) -> None:
        """Index a conversation message in FTS5 and vector stores."""
        self.fts.index_message(project_id, message.message_id, message.chat_id, message.content)
        self.vector.index_item(project_id, message.message_id, message.content)

    def search(
        self,
        project_id: str,
        query: str,
        top_k: int = 10,
        mode: str = "hybrid",  # hybrid, fts, semantic, structured
        category: Optional[str] = None,
    ) -> List[SearchResult]:
        """
        Execute hybrid search using Reciprocal Rank Fusion (RRF):
        RRF(d) = sum_m( w_m / (60 + rank_m(d)) ) * confidence
        """
        if mode not in {"hybrid", "fts", "semantic", "structured"}:
            raise ValueError("Unknown search mode")
        if not 1 <= top_k <= 100:
            raise ValueError("top_k must be between 1 and 100")
        fts_matches = []
        vec_matches = []

        if mode == "structured":
            with self.db_manager.get_project_connection(project_id) as conn:
                for table, key, expression in [("project_facts", "fact_id", "content"), ("decisions", "decision_id", "decision || ' ' || rationale"), ("messages", "message_id", "content")]:
                    rows = conn.execute(f"SELECT {key} AS id FROM {table} WHERE instr(lower({expression}), lower(?)) > 0 LIMIT ?", (query, top_k * 4)).fetchall()
                    fts_matches.extend(dict(row) for row in rows)

        if mode in ("hybrid", "fts"):
            fts_matches = self.fts.search(project_id, query, top_k=top_k * 2)

        if mode in ("hybrid", "semantic"):
            vec_matches = self.vector.search(project_id, query, top_k=top_k * 2)

        # Build rank map for RRF
        rrf_scores: Dict[str, float] = {}

        # 1. Score FTS matches
        for rank, item in enumerate(fts_matches):
            item_id = item["id"]
            score = self.fts_weight / (60.0 + rank + 1)
            rrf_scores[item_id] = rrf_scores.get(item_id, 0.0) + score

        # 2. Score Vector matches
        for rank, item in enumerate(vec_matches):
            item_id = item["id"]
            score = self.vector_weight / (60.0 + rank + 1)
            rrf_scores[item_id] = rrf_scores.get(item_id, 0.0) + score

        # Load entity details from database to construct complete SearchResults
        all_ids = list(rrf_scores.keys())
        if not all_ids:
            return []

        results: List[SearchResult] = []
        with self.db_manager.get_project_connection(project_id) as conn:
            # Query facts
            placeholders = ",".join(["?"] * len(all_ids))
            query_sql = f"""
                SELECT fact_id as id, 'fact' as type, category, content,
                       source_type, confidence, verification_status, updated_at
                FROM project_facts
                WHERE fact_id IN ({placeholders}) AND status = 'active'
            """
            params: List[Any] = list(all_ids)
            if category:
                query_sql += " AND category = ?"
                params.append(category)

            rows = conn.execute(query_sql, params).fetchall()
            for r in rows:
                base_score = rrf_scores.get(r["id"], 0.0)
                conf = float(r["confidence"]) if r["confidence"] is not None else 1.0
                age_days = max(0, time.time() - r["updated_at"]) / 86400
                final_score = base_score * conf * (1 + self.recency_weight / (1 + age_days))
                results.append(
                    SearchResult(
                        id=r["id"],
                        type=r["type"],
                        category=r["category"],
                        content=r["content"],
                        score=final_score,
                        source_type=r["source_type"],
                        confidence=conf,
                        verification_status=r["verification_status"],
                    )
                )

            # Query decisions
            dec_rows = conn.execute(
                f"""
                SELECT decision_id as id, 'decision' as type, 'decision' as category,
                       decision || ' — ' || rationale as content,
                       'user_instruction' as source_type, 1.0 as confidence, 'unverified' as verification_status
                FROM decisions
                WHERE decision_id IN ({placeholders}) AND status = 'active';
                """,
                all_ids,
            ).fetchall()
            for r in dec_rows:
                base_score = rrf_scores.get(r["id"], 0.0)
                results.append(
                    SearchResult(
                        id=r["id"],
                        type=r["type"],
                        category=r["category"],
                        content=r["content"],
                        score=base_score,
                        source_type=r["source_type"],
                        confidence=float(r["confidence"]),
                        verification_status=r["verification_status"],
                    )
                )

            rows = conn.execute(f"SELECT message_id, content FROM messages WHERE message_id IN ({placeholders})", all_ids).fetchall()
            for row in rows:
                results.append(SearchResult(id=row["message_id"], type="message", category="message", content=row["content"], score=rrf_scores[row["message_id"]], source_type="conversation", verification_status="unverified"))
        if category:
            results = [r for r in results if r.category == category]

        # Sort by final fused score descending
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]
