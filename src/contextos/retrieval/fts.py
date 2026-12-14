"""
ContextOS Full-Text Search (FTS5) Engine
Provides fast lexical retrieval for exact technical terms, code symbols, and error strings.
"""

from typing import Any, Dict, List, Optional
from contextos.storage.db import DatabaseManager

class FTS5Searcher:
    """Manages SQLite FTS5 virtual tables and BM25 queries."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self._initialized = set()

    def initialize_tables(self, project_id: str) -> None:
        """Create FTS5 virtual tables in the project database."""
        if project_id in self._initialized:
            return
        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS fts_project_facts USING fts5(
                    fact_id UNINDEXED,
                    category UNINDEXED,
                    content,
                    tokenize = 'unicode61'
                );
                """
            )
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS fts_messages USING fts5(
                    message_id UNINDEXED,
                    chat_id UNINDEXED,
                    content,
                    tokenize = 'unicode61'
                );
                """
            )
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS fts_decisions USING fts5(
                    decision_id UNINDEXED,
                    decision,
                    rationale,
                    tokenize = 'unicode61'
                );
                """
            )
            conn.commit()
        self._initialized.add(project_id)

    def index_fact(
        self, project_id: str, fact_id: str, category: str, content: str
    ) -> None:
        """Insert or replace a fact in the FTS5 index."""
        self.initialize_tables(project_id)
        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                "DELETE FROM fts_project_facts WHERE fact_id = ?;", (fact_id,)
            )
            conn.execute(
                "INSERT INTO fts_project_facts (fact_id, category, content) VALUES (?, ?, ?);",
                (fact_id, category, content),
            )
            conn.commit()

    def index_message(
        self, project_id: str, message_id: str, chat_id: str, content: str
    ) -> None:
        """Insert or replace a message in the FTS5 index."""
        self.initialize_tables(project_id)
        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                "DELETE FROM fts_messages WHERE message_id = ?;", (message_id,)
            )
            conn.execute(
                "INSERT INTO fts_messages (message_id, chat_id, content) VALUES (?, ?, ?);",
                (message_id, chat_id, content),
            )
            conn.commit()

    def index_decision(
        self, project_id: str, decision_id: str, decision: str, rationale: str
    ) -> None:
        """Insert or replace a decision in the FTS5 index."""
        self.initialize_tables(project_id)
        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                "DELETE FROM fts_decisions WHERE decision_id = ?;", (decision_id,)
            )
            conn.execute(
                "INSERT INTO fts_decisions (decision_id, decision, rationale) VALUES (?, ?, ?);",
                (decision_id, decision, rationale),
            )
            conn.commit()

    def _clean_query(self, query: str) -> str:
        """Sanitize query for FTS5 syntax."""
        # Remove special characters that cause FTS5 syntax errors
        clean = "".join([c if c.isalnum() or c in (" ", "_", "-") else " " for c in query])
        words = clean.strip().split()
        if not words:
            return ""
        # Match words with prefix wildcard for flexible technical searches
        return " OR ".join([f'"{w}"*' for w in words])

    def search(
        self, project_id: str, query: str, top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """Search across FTS5 tables with BM25 ranking."""
        self.initialize_tables(project_id)
        fts_query = self._clean_query(query)
        if not fts_query:
            return []

        results: List[Dict[str, Any]] = []
        with self.db_manager.get_project_connection(project_id) as conn:
            # 1. Search facts
            try:
                fact_rows = conn.execute(
                    """
                    SELECT fact_id, category, content, bm25(fts_project_facts) AS rank_score
                    FROM fts_project_facts
                    WHERE fts_project_facts MATCH ?
                    ORDER BY rank_score ASC
                    LIMIT ?;
                    """,
                    (fts_query, top_k),
                ).fetchall()
                for r in fact_rows:
                    results.append({
                        "id": r["fact_id"],
                        "type": "fact",
                        "category": r["category"],
                        "content": r["content"],
                        "bm25_score": abs(float(r["rank_score"])),
                    })
            except Exception:
                raise

            # 2. Search decisions
            try:
                dec_rows = conn.execute(
                    """
                    SELECT decision_id, decision, rationale, bm25(fts_decisions) AS rank_score
                    FROM fts_decisions
                    WHERE fts_decisions MATCH ?
                    ORDER BY rank_score ASC
                    LIMIT ?;
                    """,
                    (fts_query, top_k),
                ).fetchall()
                for r in dec_rows:
                    results.append({
                        "id": r["decision_id"],
                        "type": "decision",
                        "category": "decision",
                        "content": f"{r['decision']} — {r['rationale']}",
                        "bm25_score": abs(float(r["rank_score"])),
                    })
            except Exception:
                raise

            message_rows = conn.execute("SELECT message_id, content, bm25(fts_messages) AS rank_score FROM fts_messages WHERE fts_messages MATCH ? ORDER BY rank_score LIMIT ?", (fts_query, top_k)).fetchall()
            results.extend({"id": row["message_id"], "type": "message", "category": "message", "content": row["content"], "bm25_score": abs(float(row["rank_score"]))} for row in message_rows)

        # Sort combined by bm25 score
        results.sort(key=lambda x: x.get("bm25_score", 0.0), reverse=True)
        return results[:top_k]
