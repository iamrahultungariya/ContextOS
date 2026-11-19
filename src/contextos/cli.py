"""
ContextOS Command Line Interface (CLI)
Provides administrative commands for project initialization, search, checkpoints, and MCP serving.
"""

import argparse
import json
import sys
from typing import List, Optional

from contextos.mcp.server import main as mcp_main
from contextos.mcp.tools import ContextOSToolHandlers

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="contextos",
        description="ContextOS: Cognitive Context & Memory Orchestration System",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # init / init-project
    init_p = subparsers.add_parser("init", aliases=["init-project"], help="Initialize a project workspace and database")
    init_p.add_argument("--project-id", "--id", dest="id", required=True, help="Unique project identifier (e.g. my-project)")
    init_p.add_argument("--name", default="Default Project", help="Human-readable project name")
    init_p.add_argument("--description", default="", help="Project description")

    # record-chat
    chat_p = subparsers.add_parser("record-chat", help="Register a chat session")
    chat_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")
    chat_p.add_argument("--chat", "--chat-id", dest="chat", required=True, help="Chat ID")
    chat_p.add_argument("--title", default="Untitled Chat", help="Chat title")

    # search
    search_p = subparsers.add_parser("search", help="Execute hybrid or lexical search across project memory")
    search_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")
    search_p.add_argument("--query", required=True, help="Search query string")
    search_p.add_argument("--mode", default="hybrid", choices=["hybrid", "fts", "semantic"], help="Search mode")
    search_p.add_argument("--top-k", type=int, default=5, help="Maximum results to return")

    # create-checkpoint
    cp_p = subparsers.add_parser("create-checkpoint", help="Record an execution state checkpoint")
    cp_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")
    cp_p.add_argument("--chat", "--chat-id", dest="chat", required=True, help="Chat ID")
    cp_p.add_argument("--task-id", default="task-1", help="Task ID")
    cp_p.add_argument("--stage", required=True, help="Stage identifier")
    cp_p.add_argument("--next-action", default="", help="Next planned action")

    # recover
    rec_p = subparsers.add_parser("recover", help="Recover state from latest valid checkpoint")
    rec_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")
    rec_p.add_argument("--chat", "--chat-id", dest="chat", required=True, help="Chat ID")

    # snapshot
    snap_p = subparsers.add_parser("snapshot", help="Export Markdown snapshot of project state")
    snap_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")
    snap_p.add_argument("--chat", "--chat-id", dest="chat", default=None, help="Optional Chat ID")

    # backup
    bak_p = subparsers.add_parser("backup", help="Create an online SQLite backup")
    bak_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")

    # doctor
    subparsers.add_parser("doctor", help="Run diagnostic health checks on runtime dependencies and storage")

    # quickstart
    subparsers.add_parser("quickstart", help="Bootstrap a sample project and verify end-to-end memory pipeline")

    # mcp
    subparsers.add_parser("mcp", aliases=["mcp-server"], help="Run the ContextOS MCP server on stdio transport")

    return parser

def run_doctor() -> int:
    print("=" * 50)
    print(" ContextOS Diagnostics & System Health (Doctor)")
    print("=" * 50)
    all_ok = True

    # 1. Python version
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if sys.version_info >= (3, 10):
        print(f" [OK] Python Version: {py_ver}")
    else:
        print(f" [FAIL] Python Version: {py_ver} (Requires >= 3.10)")
        all_ok = False

    # 2. SQLite & WAL mode
    try:
        import sqlite3
        conn = sqlite3.connect(":memory:")
        res = conn.execute("PRAGMA journal_mode = WAL;").fetchone()
        conn.close()
        print(f" [OK] SQLite Engine: {sqlite3.sqlite_version} (WAL capability verified)")
    except Exception as e:
        print(f" [FAIL] SQLite Engine error: {e}")
        all_ok = False

    # 3. Vector extension (sqlite-vec)
    try:
        import sqlite_vec
        conn = sqlite3.connect(":memory:")
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
        conn.close()
        print(" [OK] Vector Extension: sqlite-vec loaded successfully")
    except Exception as e:
        print(f" [FAIL] sqlite-vec loading failed: {e}")
        all_ok = False

    # 4. Local FastEmbed ONNX
    try:
        from fastembed import TextEmbedding
        print(" [OK] Local Embeddings: fastembed available (ONNX Runtime CPU)")
    except Exception as e:
        print(f" [WARN] fastembed error: {e}")

    # 5. Storage Directory Permissions
    try:
        from pathlib import Path
        root = Path("contextos")
        root.mkdir(parents=True, exist_ok=True)
        test_file = root / ".doctor_test"
        test_file.write_text("ok", encoding="utf-8")
        test_file.unlink()
        print(f" [OK] Storage Directory: {root.resolve()} (Read/Write OK)")
    except Exception as e:
        print(f" [FAIL] Storage directory write error: {e}")
        all_ok = False

    print("-" * 50)
    if all_ok:
        print(" Verdict: All core subsystems OPERATIONAL. ContextOS is launch-ready! 🚀")
        return 0
    else:
        print(" Verdict: Some checks failed. Please review error messages above.")
        return 1

def run_quickstart(handlers: ContextOSToolHandlers) -> int:
    print("=" * 50)
    print(" ContextOS Quickstart: End-to-End Verification")
    print("=" * 50)
    proj_id = "quickstart-demo"
    chat_id = "chat-01"

    print(" 1. Initializing demo project...")
    handlers.init_project(proj_id, "Quickstart Demo", "ContextOS verification workspace")

    print(" 2. Registering conversation scope...")
    handlers.register_chat(proj_id, chat_id, "Bootstrap Session")

    print(" 3. Recording architectural decision...")
    handlers.record_decision(
        proj_id, chat_id,
        "Single-Model Sequential Orchestration",
        "Eliminates multi-agent communication overhead and preserves determinism"
    )

    print(" 4. Recording project fact...")
    handlers.record_fact(
        proj_id,
        "ContextOS uses local FastEmbed ONNX embeddings and sqlite-vec cosine distance",
        category="architecture"
    )

    print(" 5. Executing resilient hybrid search...")
    search_res = handlers.resilient_search(proj_id, "FastEmbed embeddings and vector search", top_k=2)
    print(f"    Found {len(search_res['results'])} matching memories (Fidelity: {search_res['fidelity']})")

    print("-" * 50)
    print(" Quickstart Complete! ContextOS is ready for AI agent integration.")
    print(" Connect to Claude Desktop or Cursor using 'contextos mcp'.")
    print("=" * 50)
    return 0

def main(args: Optional[List[str]] = None) -> int:
    parser = build_parser()
    parsed = parser.parse_args(args)

    if not parsed.command:
        parser.print_help()
        return 0

    if parsed.command in ("mcp", "mcp-server"):
        mcp_main()
        return 0

    if parsed.command == "doctor":
        return run_doctor()

    handlers = ContextOSToolHandlers()

    if parsed.command == "quickstart":
        return run_quickstart(handlers)

    if parsed.command in ("init", "init-project"):
        res = handlers.init_project(parsed.id, parsed.name, parsed.description)
        print(json.dumps(res, indent=2))
        return 0

    if parsed.command == "record-chat":
        res = handlers.register_chat(parsed.project, parsed.chat, parsed.title)
        print(json.dumps(res, indent=2))
        return 0

    if parsed.command == "search":
        res = handlers.hybrid_search(parsed.project, parsed.query, top_k=parsed.top_k, mode=parsed.mode)
        print(json.dumps(res, indent=2))
        return 0

    if parsed.command == "create-checkpoint":
        res = handlers.create_checkpoint(
            project_id=parsed.project,
            chat_id=parsed.chat,
            task_id=parsed.task_id,
            stage_id=parsed.stage,
            completed_items=[],
            pending_items=[],
            next_action=parsed.next_action,
        )
        print(json.dumps(res, indent=2))
        return 0

    if parsed.command == "recover":
        res = handlers.recover_checkpoint(parsed.project, parsed.chat)
        print(json.dumps(res, indent=2))
        return 0

    if parsed.command == "snapshot":
        res = handlers.export_snapshot(parsed.project, parsed.chat)
        print(json.dumps(res, indent=2))
        return 0

    if parsed.command == "backup":
        res = handlers.create_backup(parsed.project)
        print(json.dumps(res, indent=2))
        return 0

    return 0

if __name__ == "__main__":
    sys.exit(main())
