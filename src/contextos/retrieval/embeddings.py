"""
ContextOS Local Embedding Service
Generates local ONNX embeddings with fastembed and local disk caching.
Zero external cloud embedding API dependencies.
"""

from pathlib import Path
from typing import List, Optional
import numpy as np

class LocalEmbeddingService:
    """Provides local embedding generation using fastembed and CPU ONNX Runtime."""

    def __init__(
        self,
        model_id: str = "BAAI/bge-small-en-v1.5",
        dimensions: int = 384,
        cache_dir: Optional[str] = None,
    ):
        self.model_id = model_id
        self.dimensions = dimensions
        self.cache_dir = cache_dir or "contextos/indexes/model-cache"
        self._model = None

    def _get_model(self):
        """Lazy loader for fastembed TextEmbedding model."""
        if self._model is None:
            from fastembed import TextEmbedding

            cache_path = Path(self.cache_dir)
            cache_path.mkdir(parents=True, exist_ok=True)
            self._model = TextEmbedding(
                model_name=self.model_id,
                cache_dir=str(cache_path),
            )
        return self._model

    def embed_text(self, text: str) -> List[float]:
        """Embed a single passage text and return float vector."""
        model = self._get_model()
        generator = model.embed([text])
        vector = next(generator)
        return [float(x) for x in vector]

    def embed_query(self, query: str) -> List[float]:
        """Embed a search query text and return float vector."""
        model = self._get_model()
        generator = model.query_embed(query)
        vector = next(generator)
        return [float(x) for x in vector]

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Embed a batch of texts and return list of float vectors."""
        if not texts:
            return []
        model = self._get_model()
        generator = model.embed(texts)
        return [[float(x) for x in vec] for vec in generator]
