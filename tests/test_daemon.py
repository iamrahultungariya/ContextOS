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


def test_daemon_socket_authentication_and_model_identity(tmp_path, monkeypatch):
    import json
    import socket
    import threading
    import contextos.daemon as module
    monkeypatch.setattr(module, "_token_path", lambda port: tmp_path / "daemon.token")
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    class Model:
        def embed(self, texts):
            return iter([[1.0, 2.0] for _ in texts])
        def query_embed(self, query):
            return iter([[1.0, 2.0]])
    daemon = EmbeddingDaemon(port=port, model_id="test-model")
    monkeypatch.setattr(daemon, "_get_model", lambda: Model())
    thread = threading.Thread(target=daemon.run_server, daemon=True)
    thread.start()
    client = EmbeddingDaemonClient(port=port)
    try:
        deadline = time.monotonic() + 5
        while not client.is_running() and time.monotonic() < deadline:
            time.sleep(.01)
        assert client.is_running()
        with socket.create_connection(("127.0.0.1", port), timeout=2) as connection:
            connection.sendall(b'{"action":"stop","token":"invalid"}\n')
            assert "authentication" in json.loads(connection.recv(4096))["error"].lower()
        assert client.is_running()
        client.expected_model = "different-model"
        assert client.embed_query("hello") is None
        client.expected_model = "test-model"
        assert client.embed_query("hello") == [1.0, 2.0]
    finally:
        client.expected_model = None
        client.stop()
        thread.join(timeout=5)
        assert not thread.is_alive()
