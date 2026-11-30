"""Unit tests for ContextOS fastembed Persistent Daemon and Client."""

import pytest
import time
from unittest.mock import MagicMock, patch
from contextos.daemon import EmbeddingDaemon, EmbeddingDaemonClient
from contextos.retrieval.embeddings import LocalEmbeddingService


def test_daemon_client_fallback_when_offline():
    client = EmbeddingDaemonClient(port=59999)
    assert client.is_running() is False
    assert client.embed_batch(["hello"]) is None
    assert client.embed_query("hello") is None


def test_daemon_client_and_server_in_memory_or_mock():
    # Test client communication with a mocked socket or server
    client = EmbeddingDaemonClient(port=58421)
    with patch.object(client, "send_request") as mock_send:
        mock_send.return_value = {"status": "ok", "model": "test-model", "uptime": 10.0}
        status = client.status()
        assert status is not None
        assert status["model"] == "test-model"

        mock_send.return_value = {"vectors": [[0.1, 0.2, 0.3]]}
        vectors = client.embed_batch(["test text"])
        assert vectors == [[0.1, 0.2, 0.3]]

        mock_send.return_value = {"vector": [0.4, 0.5, 0.6]}
        q_vec = client.embed_query("test query")
        assert q_vec == [0.4, 0.5, 0.6]


def test_local_embedding_service_uses_daemon_when_available():
    service = LocalEmbeddingService()
    service.daemon_client = MagicMock(spec=EmbeddingDaemonClient)
    service.daemon_client.embed_batch.return_value = [[1.0, 2.0, 3.0]]
    service.daemon_client.embed_query.return_value = [4.0, 5.0, 6.0]

    # Should use daemon without touching local model
    res_batch = service.embed_batch(["sample"])
    assert res_batch == [[1.0, 2.0, 3.0]]
    assert service._model is None  # Never loaded ONNX in-process!

    res_text = service.embed_text("sample")
    assert res_text == [1.0, 2.0, 3.0]

    res_query = service.embed_query("sample query")
    assert res_query == [4.0, 5.0, 6.0]
    assert service._model is None
