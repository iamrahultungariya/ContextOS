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

    # init-project
    init_p = subparsers.add_parser("init-project", help="Initialize a project workspace and database")
    init_p.add_argument("--id", required=True, help="Unique project identifier (e.g. proj-001)")
    init_p.add_argument("--name", required=True, help="Human-readable project name")
    init_p.add_argument("--description", default="", help="Project description")

    # record-chat
    chat_p = subparsers.add_parser("record-chat", help="Register a chat session")
    chat_p.add_argument("--project", required=True, help="Project ID")
    chat_p.add_argument("--chat", required=True, help="Chat ID")
    chat_p.add_argument("--title", default="Untitled Chat", help="Chat title")

    # search
    search_p = subparsers.add_parser("search", help="Execute hybrid or lexical search across project memory")
    search_p.add_argument("--project", required=True, help="Project ID")
    search_p.add_argument("--query", required=True, help="Search query string")
    search_p.add_argument("--mode", default="hybrid", choices=["hybrid", "fts", "semantic"], help="Search mode")
    search_p.add_argument("--top-k", type=int, default=5, help="Maximum results to return")

    # create-checkpoint
    cp_p = subparsers.add_parser("create-checkpoint", help="Record an execution state checkpoint")
    cp_p.add_argument("--project", required=True, help="Project ID")
    cp_p.add_argument("--chat", required=True, help="Chat ID")
    cp_p.add_argument("--task-id", default="task-1", help="Task ID")
    cp_p.add_argument("--stage", required=True, help="Stage identifier")
    cp_p.add_argument("--next-action", default="", help="Next planned action")

    # recover
    rec_p = subparsers.add_parser("recover", help="Recover state from latest valid checkpoint")
    rec_p.add_argument("--project", required=True, help="Project ID")
    rec_p.add_argument("--chat", required=True, help="Chat ID")

    # snapshot
    snap_p = subparsers.add_parser("snapshot", help="Export Markdown snapshot of project state")
    snap_p.add_argument("--project", required=True, help="Project ID")
    snap_p.add_argument("--chat", default=None, help="Optional Chat ID")

    # backup
    bak_p = subparsers.add_parser("backup", help="Create an online SQLite backup")
    bak_p.add_argument("--project", required=True, help="Project ID")

    # mcp
    subparsers.add_parser("mcp", help="Run the ContextOS MCP server on stdio transport")

    return parser

def main(args: Optional[List[str]] = None) -> int:
    parser = build_parser()
    parsed = parser.parse_args(args)

    if not parsed.command:
        parser.print_help()
        return 0

    if parsed.command == "mcp":
        mcp_main()
        return 0

    handlers = ContextOSToolHandlers()

    if parsed.command == "init-project":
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
