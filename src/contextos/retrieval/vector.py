"""
ContextOS Vector Search Engine
Integrates sqlite-vec with local fastembed embeddings for fast, on-device semantic retrieval.
"""

from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional
import sqlite_vec

from contextos.retrieval.embeddings import LocalEmbeddingService
from contextos.storage.db import DatabaseManager

class VectorSearcher:
    """Manages sqlite-vec virtual tables and semantic nearest-neighbor search."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        embedding_service: Optional[LocalEmbeddingService] = None,
        dimensions: int = 384,
    ):
        self.db_manager = db_manager
        self.embedding_service = embedding_service or LocalEmbeddingService(dimensions=dimensions)
        self.dimensions = dimensions
        self._initialized = set()

    def initialize_tables(self, project_id: str) -> None:
        """Create sqlite-vec virtual table if not exists."""
        if project_id in self._initialized:
            return
        with self.db_manager.get_project_connection(project_id) as conn:
            conn.execute(
                f"""
                CREATE VIRTUAL TABLE IF NOT EXISTS vec_memories USING vec0(
                    item_id text primary key,
                    embedding float[{self.dimensions}]
                );
                """
            )
            conn.commit()
        self._initialized.add(project_id)

    def index_item(
        self,
        project_id: str,
        item_id: str,
        text: str,
        vector: Optional[List[float]] = None,
    ) -> List[float]:
        """Generate embedding and index vector in vec_memories."""
        self.initialize_tables(project_id)
        if vector is None:
            vector = self.embedding_service.embed_text(text)

        raw_bytes = sqlite_vec.serialize_float32(vector)

        with self.db_manager.get_project_connection(project_id) as conn:
            # Delete if existing to allow upsert
            conn.execute("DELETE FROM vec_memories WHERE item_id = ?;", (item_id,))
            conn.execute(
                "INSERT INTO vec_memories (item_id, embedding) VALUES (?, ?);",
                (item_id, raw_bytes),
            )
            # Record in embeddings table for metadata
            conn.execute(
                """
                INSERT INTO embeddings (embedding_id, memory_id, model_id, dimensions, vector_reference)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(embedding_id) DO NOTHING;
                """,
                (f"emb_{item_id}", item_id, self.embedding_service.model_id, self.dimensions, str(raw_bytes[:8])),
            )
            conn.commit()

        return vector

    def search(
        self, project_id: str, query: str, top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """Search nearest items using sqlite-vec."""
        self.initialize_tables(project_id)
        query_vec = self.embedding_service.embed_query(query)
        raw_bytes = sqlite_vec.serialize_float32(query_vec)

        results: List[Dict[str, Any]] = []
        with self.db_manager.get_project_connection(project_id) as conn:
            try:
                rows = conn.execute(
                    """
                    SELECT item_id, distance
                    FROM vec_memories
                    WHERE embedding MATCH ? AND k = ?;
                    """,
                    (raw_bytes, top_k),
                ).fetchall()

                for r in rows:
                    dist = float(r["distance"])
                    # vec0 defaults to L2 distance; expose a monotonic bounded score.
                    sim = 1.0 / (1.0 + dist)
                    results.append({
                        "id": r["item_id"],
                        "distance": dist,
                        "similarity": sim,
                    })
            except Exception:
                raise

        return results
