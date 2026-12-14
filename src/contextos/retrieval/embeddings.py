"""
ContextOS Local Embedding Service
Generates local ONNX embeddings with fastembed and local disk caching.
Zero external cloud embedding API dependencies.
"""

import os
from pathlib import Path
from typing import List, Optional
import numpy as np

from contextos.daemon import EmbeddingDaemonClient

class LocalEmbeddingService:
    """Provides local embedding generation using fastembed and CPU ONNX Runtime,
    with automatic persistent daemon acceleration when available.
    """

    def __init__(
        self,
        model_id: str = "BAAI/bge-small-en-v1.5",
        dimensions: int = 384,
        cache_dir: Optional[str] = None,
        daemon_port: int = 58421,
    ):
        self.model_id = model_id
        self.dimensions = dimensions
        self.cache_dir = os.environ.get("CONTEXTOS_MODEL_CACHE") or cache_dir or "contextos/indexes/model-cache"
        self.daemon_client = EmbeddingDaemonClient(port=daemon_port)
        self.daemon_client.expected_model = model_id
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
        vectors = self.embed_batch([text])
        if vectors:
            return vectors[0]
        model = self._get_model()
        generator = model.embed([text])
        vector = next(generator)
        return [float(x) for x in vector]

    def embed_query(self, query: str) -> List[float]:
        """Embed a search query text and return float vector."""
        if self.daemon_client:
            daemon_vec = self.daemon_client.embed_query(query)
            if daemon_vec is not None:
                return daemon_vec

        model = self._get_model()
        generator = model.query_embed(query)
        vector = next(generator)
        return [float(x) for x in vector]

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Embed a batch of texts and return list of float vectors."""
        if not texts:
            return []

        if self.daemon_client:
            daemon_vecs = self.daemon_client.embed_batch(texts)
            if daemon_vecs is not None:
                return daemon_vecs

        model = self._get_model()
        generator = model.embed(texts)
        return [[float(x) for x in vec] for vec in generator]
