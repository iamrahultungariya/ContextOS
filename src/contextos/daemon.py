"""ContextOS fastembed Persistent Daemon and Client.

Keeps the ONNX embedding model warm in memory to eliminate 3-8s cold-start latency
per CLI call. Falls back transparently to in-process embedding when offline.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import secrets
from contextos.storage.files import atomic_write
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_DAEMON_PORT = 58421
DEFAULT_DAEMON_HOST = "127.0.0.1"
MAX_FRAME_BYTES = 1024 * 1024


def _token_path(port):
    return Path.home() / ".contextos" / f"daemon-{port}.token"


def _read_frame(sock):
    chunks = bytearray()
    while True:
        data = sock.recv(min(65536, MAX_FRAME_BYTES + 1 - len(chunks)))
        if not data:
            raise ValueError("Incomplete daemon frame")
        chunks.extend(data)
        if len(chunks) > MAX_FRAME_BYTES:
            raise ValueError("Daemon frame exceeds maximum size")
        if b"\n" in data:
            return json.loads(bytes(chunks).split(b"\n", 1)[0])



class EmbeddingDaemonClient:
    """Lightweight TCP client communicating with the local persistent embedding daemon."""

    def __init__(self, host: str = DEFAULT_DAEMON_HOST, port: int = DEFAULT_DAEMON_PORT):
        if host not in {"127.0.0.1", "localhost"}:
            raise ValueError("Embedding daemon accepts loopback hosts only")
        self.host = host
        self.port = port
        self.expected_model = None

    def send_request(self, req: Dict[str, Any], timeout: float = 5.0) -> Optional[Dict[str, Any]]:
        """Send a single JSON request to the daemon and receive a JSON response."""
        try:
            token = _token_path(self.port).read_text(encoding="utf-8").strip()
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(timeout)
                sock.connect((self.host, self.port))
                req = {**req, "token": token, "expected_model": self.expected_model}
                payload = json.dumps(req) + "\n"
                if len(payload.encode()) > MAX_FRAME_BYTES:
                    return None
                sock.sendall(payload.encode("utf-8"))

                return _read_frame(sock)
        except (socket.error, socket.timeout, json.JSONDecodeError, OSError, ValueError):
            return None

    def is_running(self) -> bool:
        """Check if the embedding daemon is alive and responding to pings."""
        resp = self.send_request({"action": "ping"}, timeout=0.2)
        return resp is not None and resp.get("status") == "ok"

    def status(self) -> Optional[Dict[str, Any]]:
        """Fetch daemon status and diagnostics."""
        return self.send_request({"action": "ping"}, timeout=1.0)

    def embed_batch(self, texts: List[str]) -> Optional[List[List[float]]]:
        """Request batch embeddings from the daemon. Returns None on failure."""
        if not texts:
            return []
        resp = self.send_request({"action": "embed", "texts": texts}, timeout=15.0)
        if resp and "vectors" in resp:
            return resp["vectors"]
        return None

    def embed_query(self, query: str) -> Optional[List[float]]:
        """Request query embedding from the daemon. Returns None on failure."""
        resp = self.send_request({"action": "query", "query": query}, timeout=10.0)
        if resp and "vector" in resp:
            return resp["vector"]
        return None

    def stop(self) -> bool:
        """Instruct the daemon to shut down cleanly."""
        resp = self.send_request({"action": "stop"}, timeout=2.0)
        return resp is not None and resp.get("status") == "stopping"


class EmbeddingDaemon:
    """Persistent local daemon that loads fastembed TextEmbedding once into RAM."""

    def __init__(
        self,
        host: str = DEFAULT_DAEMON_HOST,
        port: int = DEFAULT_DAEMON_PORT,
        model_id: str = "BAAI/bge-small-en-v1.5",
        cache_dir: Optional[str] = None,
    ):
        if host not in {"127.0.0.1", "localhost"}:
            raise ValueError("Embedding daemon accepts loopback hosts only")
        self.host = host
        self.port = port
        self.model_id = model_id
        self.cache_dir = cache_dir or "contextos/indexes/model-cache"
        self._model = None
        self._running = False
        self._start_time: float = 0.0

    def _get_model(self):
        if self._model is None:
            from fastembed import TextEmbedding

            cache_path = Path(self.cache_dir)
            cache_path.mkdir(parents=True, exist_ok=True)
            self._model = TextEmbedding(model_name=self.model_id, cache_dir=str(cache_path))
        return self._model

    def run_server(self) -> None:
        """Run the embedding daemon server synchronously."""
        model = self._get_model()  # Pre-warm model in memory
        self._start_time = time.time()
        self._running = True

        server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_sock.bind((self.host, self.port))
        server_sock.listen(16)
        token = secrets.token_urlsafe(32)
        atomic_write(_token_path(self.port), token)
        os.chmod(_token_path(self.port), 0o600)
        server_sock.settimeout(1.0)

        print(f"[ContextOS Daemon] Warm and listening on {self.host}:{self.port} (PID: {os.getpid()})")

        while self._running:
            try:
                conn, _ = server_sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            with conn:
                try:
                    conn.settimeout(2.0)
                    req = _read_frame(conn)
                    if not isinstance(req, dict) or not secrets.compare_digest(str(req.get("token", "")), token):
                        raise ValueError("Daemon authentication failed")
                    if req.get("expected_model") not in (None, self.model_id):
                        raise ValueError("Embedding model mismatch")
                    action = req.get("action")

                    if action == "ping":
                        resp = {
                            "status": "ok",
                            "model": self.model_id,
                            "pid": os.getpid(),
                            "uptime_seconds": round(time.time() - self._start_time, 2),
                        }
                    elif action == "embed":
                        texts = req.get("texts", [])
                        if not isinstance(texts, list) or len(texts) > 128 or any(not isinstance(t, str) or len(t) > 100000 for t in texts):
                            raise ValueError("Invalid embedding batch")
                        gen = model.embed(texts)
                        vectors = [[float(x) for x in v] for v in gen]
                        resp = {"vectors": vectors}
                    elif action == "query":
                        query = req.get("query", "")
                        if not isinstance(query, str) or len(query) > 100000:
                            raise ValueError("Invalid query")
                        gen = model.query_embed(query)
                        vector = [float(x) for x in next(gen)]
                        resp = {"vector": vector}
                    elif action == "stop":
                        resp = {"status": "stopping"}
                        self._running = False
                    else:
                        resp = {"error": f"Unknown action: {action}"}

                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                except Exception as e:
                    try:
                        conn.sendall((json.dumps({"error": str(e)}) + "\n").encode("utf-8"))
                    except OSError:
                        pass

        server_sock.close()
        print("[ContextOS Daemon] Stopped.")

    def start_background(self) -> Dict[str, Any]:
        """Launch the daemon in the background as a detached process."""
        client = EmbeddingDaemonClient(host=self.host, port=self.port)
        if client.is_running():
            status = client.status() or {}
            return {
                "success": True,
                "status": "already_running",
                "port": self.port,
                "pid": status.get("pid"),
                "uptime": status.get("uptime_seconds"),
            }

        cmd = [sys.executable, "-m", "contextos.daemon", "run", "--port", str(self.port), "--host", self.host, "--model-id", self.model_id, "--cache-dir", self.cache_dir]
        flags = 0
        if sys.platform == "win32":
            # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
            flags = 0x08000000 | 0x00000200

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True if sys.platform != "win32" else False,
            start_new_session=True if sys.platform != "win32" else False,
        )

        # Wait for daemon to become ready (up to 8 seconds)
        for _ in range(16):
            time.sleep(0.5)
            if client.is_running():
                return {
                    "success": True,
                    "status": "started",
                    "port": self.port,
                    "pid": proc.pid,
                }

        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        return {
            "success": False,
            "status": "timeout_starting",
            "port": self.port,
            "pid": proc.pid,
            "error": "Daemon started process but failed ping healthcheck within 8s",
        }


def main():
    parser = argparse.ArgumentParser(description="ContextOS fastembed Persistent Daemon")
    parser.add_argument("command", choices=["run", "start", "stop", "status"], help="Daemon command")
    parser.add_argument("--port", type=int, default=DEFAULT_DAEMON_PORT, help="Port to listen on")
    parser.add_argument("--host", default=DEFAULT_DAEMON_HOST, help="Host to bind to")
    parser.add_argument("--model-id", default="BAAI/bge-small-en-v1.5")
    parser.add_argument("--cache-dir", default="contextos/indexes/model-cache")
    args = parser.parse_args()

    client = EmbeddingDaemonClient(host=args.host, port=args.port)

    if args.command == "run":
        daemon = EmbeddingDaemon(host=args.host, port=args.port, model_id=args.model_id, cache_dir=args.cache_dir)
        daemon.run_server()
    elif args.command == "start":
        daemon = EmbeddingDaemon(host=args.host, port=args.port, model_id=args.model_id, cache_dir=args.cache_dir)
        res = daemon.start_background()
        print(json.dumps(res, indent=2))
    elif args.command == "status":
        status = client.status()
        if status:
            print(json.dumps({"running": True, **status}, indent=2))
        else:
            print(json.dumps({"running": False, "port": args.port}, indent=2))
    elif args.command == "stop":
        stopped = client.stop()
        print(json.dumps({"stopped": stopped}, indent=2))


if __name__ == "__main__":
    main()
