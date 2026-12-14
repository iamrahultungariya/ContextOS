"""Install the actual wheel outside the checkout and exercise CLI + MCP stdio."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import venv
import zipfile


def check(wheel):
    wheel = Path(wheel).resolve()
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        for required in ["contextos/capabilities/default_capabilities.json", "contextos/tools/default_tools.json", "contextos/agents/manifests/developer.json", "contextos/data/skill/SKILL.md", "contextos/data/skill/migrations/002_reliability.sql"]:
            assert required in names, required
    with tempfile.TemporaryDirectory(prefix="contextos-wheel-") as directory:
        root = Path(directory).resolve()
        environment = root / "venv"
        venv.EnvBuilder(with_pip=True, system_site_packages=True).create(environment)
        python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env["CONTEXTOS_ROOT"] = str(root / "data")
        env["CONTEXTOS_WORKSPACE"] = str(root)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        subprocess.run([str(python), "-m", "pip", "install", "--no-deps", "--ignore-installed", str(wheel)], check=True, cwd=root, env=env, capture_output=True)
        subprocess.run([str(python), "-I", "-c", "import contextos,sys,pathlib; assert pathlib.Path(contextos.__file__).resolve().is_relative_to(pathlib.Path(sys.prefix).resolve())"], check=True, cwd=root, env=env)
        def cli(*args):
            result = subprocess.run([str(python), "-I", "-m", "contextos.cli", *args], cwd=root, env=env, capture_output=True, text=True, timeout=60)
            assert result.returncode == 0, result.stderr
            return json.loads(result.stdout)
        assert cli("bootstrap")["success"]
        assert cli("status")["agents_count"] == 9
        assert cli("init", "--project-id", "smoke")["status"] == "initialized"
        assert cli("search", "--project-id", "smoke", "--query", "empty", "--mode", "fts")["results"] == []
        cli("create-checkpoint", "--project-id", "smoke", "--stage", "setup")
        process = subprocess.Popen([str(python), "-I", "-m", "contextos.mcp.server"], cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        responses = queue.Queue()
        def reader():
            for line in process.stdout:
                responses.put(json.loads(line))
        threading.Thread(target=reader, daemon=True).start()
        def send(message):
            process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()
        def request(identifier, method, params):
            send({"jsonrpc": "2.0", "id": identifier, "method": method, "params": params})
            while True:
                result = responses.get(timeout=45)
                if result.get("id") == identifier:
                    assert "error" not in result, result
                    return result["result"]
        try:
            request(1, "initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "contextos-smoke", "version": "1"}})
            send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            tools = request(2, "tools/list", {})["tools"]
            assert any(t["name"] == "contextos_record_message" for t in tools)
            result = request(3, "tools/call", {"name": "contextos_init_project", "arguments": {"project_id": "mcp-smoke", "name": "MCP smoke"}})
            assert not result.get("isError"), result
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=10)
        print("PASS: wheel assets, isolated install, bootstrap, CLI, checkpoint alias and MCP stdio")


if __name__ == "__main__":
    check(sys.argv[1])
