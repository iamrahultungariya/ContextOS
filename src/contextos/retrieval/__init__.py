"""
ContextOS Retrieval Layer
Provides Local Embeddings, FTS5 lexical search, sqlite-vec vector search, and Hybrid RRF ranking.
"""

from contextos.retrieval.embeddings import LocalEmbeddingService
from contextos.retrieval.fts import FTS5Searcher
from contextos.retrieval.vector import VectorSearcher
from contextos.retrieval.hybrid import HybridRetrievalEngine, SearchResult

__all__ = [
    "LocalEmbeddingService",
    "FTS5Searcher",
    "VectorSearcher",
    "HybridRetrievalEngine",
    "SearchResult",
]
