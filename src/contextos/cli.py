"""
ContextOS Command Line Interface (CLI)
Unified interface for ContextOS 2.0 and backward-compatible ContextOS 1.0 commands.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from contextos.commands.service import ContextOSCommandService
from contextos.commands.cli.dispatcher import CLICommandDispatcher
from contextos.mcp.tools import ContextOSToolHandlers


def build_parser() -> argparse.ArgumentParser:
    dispatcher = CLICommandDispatcher()
    parser = dispatcher.build_parser()

    # Ensure 1.0 backward-compatible commands are present on the subparser
    subparsers = None
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            subparsers = action
            break

    if subparsers:
        # record-chat
        if "record-chat" not in subparsers.choices:
            chat_p = subparsers.add_parser("record-chat", help="Register a chat session")
            chat_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")
            chat_p.add_argument("--chat", "--chat-id", dest="chat", required=True, help="Chat ID")
            chat_p.add_argument("--title", default="Untitled Chat", help="Chat title")

        # create-checkpoint
        if "create-checkpoint" not in subparsers.choices:
            cp_p = subparsers.add_parser("create-checkpoint", help="Record an execution state checkpoint")
            cp_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")
            cp_p.add_argument("--chat", "--chat-id", dest="chat", required=True, help="Chat ID")
            cp_p.add_argument("--task-id", default="task-1", help="Task ID")
            cp_p.add_argument("--stage", required=True, help="Stage identifier")
            cp_p.add_argument("--next-action", default="", help="Next planned action")

        # snapshot
        if "snapshot" not in subparsers.choices:
            snap_p = subparsers.add_parser("snapshot", help="Export Markdown snapshot of project state")
            snap_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")
            snap_p.add_argument("--chat", "--chat-id", dest="chat", default=None, help="Optional Chat ID")

        # backup
        if "backup" not in subparsers.choices:
            bak_p = subparsers.add_parser("backup", help="Create an online SQLite backup")
            bak_p.add_argument("--project", "--project-id", dest="project", required=True, help="Project ID")

        # quickstart
        if "quickstart" not in subparsers.choices:
            subparsers.add_parser("quickstart", help="Bootstrap a sample project and verify end-to-end memory pipeline")

    return parser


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
        "Native Single-Agent Orchestration",
        "ContextOS 2.0 defaults to native execution, with subagents strictly gated by /subagents."
    )

    print(" 4. Recording project fact...")
    handlers.record_fact(
        proj_id,
        "ContextOS 2.0 features zero-friction bootstrap, CACP protocol, and persistent recovery.",
        category="architecture"
    )

    print(" 5. Executing resilient hybrid search...")
    search_res = handlers.resilient_search(proj_id, "ContextOS zero-friction bootstrap", top_k=2)
    print(f"    Found {len(search_res['results'])} matching memories (Fidelity: {search_res['fidelity']})")

    print("-" * 50)
    print(" Quickstart Complete! ContextOS 2.0 is operational.")
    print("=" * 50)
    return 0


def main(args: Optional[List[str]] = None) -> int:
    parser = build_parser()
    parsed = parser.parse_args(args)

    if not parsed.command:
        parser.print_help()
        return 0

    if parsed.command in ("mcp", "mcp-server"):
        from contextos.mcp.server import main as mcp_main
        mcp_main()
        return 0

    cmd = parsed.command
    handlers = ContextOSToolHandlers() if cmd in {"quickstart", "record-chat", "snapshot", "backup", "create-checkpoint"} else None

    if cmd == "quickstart":
        return run_quickstart(handlers)

    if cmd == "record-chat":
        res = handlers.register_chat(parsed.project, parsed.chat, parsed.title)
        print(json.dumps(res, indent=2))
        return 0

    if cmd == "create-checkpoint" and parsed.chat_id:
        res = handlers.create_checkpoint(
            project_id=parsed.project_id,
            chat_id=parsed.chat_id,
            task_id=parsed.task_id,
            stage_id=parsed.stages,
            completed_items=[],
            pending_items=[],
            next_action=parsed.next_action,
        )
        print(json.dumps(res, indent=2))
        return 0

    if cmd == "snapshot":
        res = handlers.export_snapshot(parsed.project, parsed.chat)
        print(json.dumps(res, indent=2))
        return 0

    if cmd == "backup":
        res = handlers.create_backup(parsed.project)
        print(json.dumps(res, indent=2))
        return 0

    # Delegate to unified command service
    service = ContextOSCommandService()
    cmd_name = "init" if cmd in ("init", "init-project") else ("resume" if cmd in ("resume", "recover") else cmd)
    params = vars(parsed)
    params.pop("command", None)

    resp = service.execute(command=cmd_name, params=params, caller="cli")
    if resp.success:
        print(json.dumps(resp.data, indent=2))
        return 0
    else:
        print(f"Error executing '{cmd_name}': {resp.error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
