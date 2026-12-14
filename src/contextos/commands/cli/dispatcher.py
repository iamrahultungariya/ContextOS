"""CLI Command Dispatcher for ContextOS 2.0.

Provides unified command dispatching over the shared ContextOSCommandService.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional
from contextos.commands.service import ContextOSCommandService


class CLICommandDispatcher:
    def __init__(self, service: Optional[ContextOSCommandService] = None):
        self.service = service

    def build_parser(self) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(
            prog="contextos",
            description="ContextOS 2.0 — Autonomous Execution, Orchestration & Zero-Friction Architecture"
        )
        subparsers = parser.add_subparsers(dest="command", help="Available commands")

        # init
        init_p = subparsers.add_parser("init", aliases=["init-project"], help="Initialize project and storage")
        init_p.add_argument("--project-id", "--id", dest="project_id", default="default-project", help="Project identifier")
        init_p.add_argument("--name", default="Default Project", help="Project name")
        init_p.add_argument("--description", default="", help="Project description")

        # status
        subparsers.add_parser("status", help="Show system, capability, and manifest status")

        # doctor
        subparsers.add_parser("doctor", help="Run diagnostic health checks on runtime dependencies and storage")

        # help
        subparsers.add_parser("help", help="Display help and supported command documentation")

        # tools
        tools_p = subparsers.add_parser("tools", help="List available machine-readable tool schemas")
        tools_p.add_argument("--category", default=None, help="Filter tools by category")

        # agents
        subparsers.add_parser("agents", help="List specialist agent capability manifests")

        # memory
        mem_p = subparsers.add_parser("memory", help="Query project memory state")
        mem_p.add_argument("--project", "--project-id", dest="project_id", default="default-project", help="Project ID")

        # search
        search_p = subparsers.add_parser("search", help="Execute hybrid search across project memory")
        search_p.add_argument("--project", "--project-id", dest="project_id", default="default-project", help="Project ID")
        search_p.add_argument("--query", required=True, help="Search query string")
        search_p.add_argument("--mode", choices=["hybrid", "fts", "semantic", "structured"], default="hybrid")
        search_p.add_argument("--top-k", type=int, default=5, help="Number of results")

        # bootstrap
        boot_p = subparsers.add_parser("bootstrap", help="Run zero-friction bootstrap and editor configuration")
        boot_p.add_argument("--install-integrations", action="store_true", help="Install detected editor configurations")
        boot_p.add_argument("--project-id", default="default-project", help="Project identifier")

        # plan
        plan_p = subparsers.add_parser("plan", help="Generate or inspect execution plan")
        plan_p.add_argument("--request", default="Default objective", help="Execution goal or request")
        plan_p.add_argument("--mode", default=None, choices=["quick", "deep", "long"], help="Execution mode")

        # execute
        exec_p = subparsers.add_parser("execute", help="Execute planned stages natively")
        exec_p.add_argument("--project-id", default="default-project")
        exec_p.add_argument("--request", default="Default execution task", help="Execution goal or request")
        exec_p.add_argument("--mode", default=None, choices=["quick", "deep", "long"], help="Execution mode")
        exec_p.add_argument("--task-id", default=None, help="Task identifier")
        exec_p.add_argument("--subagents", action="store_true", help="Explicitly authorize specialist subagent execution")

        # resume
        res_p = subparsers.add_parser("resume", aliases=["recover"], help="Resume execution from latest checkpoint")
        res_p.add_argument("--execution-id", "--id", dest="execution_id", default=None, help="Execution ID")
        res_p.add_argument("--project", "--project-id", dest="project_id", default="default-project", help="Project ID")
        res_p.add_argument("--chat", "--chat-id", dest="chat_id", default="default-chat", help="Chat ID")

        # daemon
        daemon_p = subparsers.add_parser("daemon", help="Manage fastembed persistent background daemon")
        daemon_p.add_argument("action", nargs="?", default="status", choices=["start", "stop", "status"], help="Daemon action")
        daemon_p.add_argument("--port", type=int, default=58421, help="Daemon port")

        # load-context
        ctx_p = subparsers.add_parser("load-context", help="Load project context block for new chats")
        ctx_p.add_argument("--context-limit", type=int, default=None)
        ctx_p.add_argument("--project", "--project-id", dest="project_id", default=None, help="Project ID")

        # budget
        bud_p = subparsers.add_parser("budget", help="Inspect real-time token budget consumption")
        bud_p.add_argument("--project", "--project-id", dest="project_id", default=None, help="Project ID")
        bud_p.add_argument("--max-tokens", type=int, default=200000, help="Model context window limit")

        # checkpoint
        cp_p = subparsers.add_parser("checkpoint", aliases=["create-checkpoint"], help="Create durable checkpoint")
        cp_p.add_argument("--project", "--project-id", dest="project_id", default="default-project")
        cp_p.add_argument("--chat", "--chat-id", dest="chat_id", default=None)
        cp_p.add_argument("--execution-id", "--id", dest="execution_id", default=None, help="Execution ID")
        cp_p.add_argument("--task-id", default="task-manual", help="Task ID")
        cp_p.add_argument("--stage", "--stages", dest="stages", default="", help="Comma-separated stage names")
        cp_p.add_argument("--next-action", default="continue", help="Next planned action or stage")
        cp_p.add_argument("--batch", action="store_true", help="Batch multiple stages into atomic checkpoint")

        # audit
        subparsers.add_parser("audit", help="Inspect structured execution audit logs")

        # config
        subparsers.add_parser("config", help="Inspect configuration settings")

        # migrate
        subparsers.add_parser("migrate", help="Run database schema migrations")

        # version
        subparsers.add_parser("version", help="Show ContextOS version")

        # mcp
        subparsers.add_parser("mcp", aliases=["mcp-server"], help="Start stdio MCP server")

        return parser

    def run(self, argv: Optional[List[str]] = None) -> int:
        parser = self.build_parser()
        args = parser.parse_args(argv)

        if not args.command:
            parser.print_help()
            return 0

        if args.command in ("mcp", "mcp-server"):
            from contextos.mcp.server import main as mcp_main
            mcp_main()
            return 0

        cmd_name = (
            "init" if args.command == "init-project"
            else ("resume" if args.command == "recover"
            else ("checkpoint" if args.command == "create-checkpoint"
            else args.command))
        )
        params = vars(args)
        params.pop("command", None)

        service = self.service or ContextOSCommandService()
        resp = service.execute(command=cmd_name, params=params, caller="cli")
        if resp.success:
            print(json.dumps(resp.data, indent=2))
            return 0
        else:
            print(f"Error executing '{cmd_name}': {resp.error}", file=sys.stderr)
            return 1
