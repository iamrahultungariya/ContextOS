"""ContextOS AI Slash Command Parser.

Parses AI slash commands (/ctx <cmd> and /subagents) with strict authorization checks.
Rejects quoted, embedded, or simulated subagent invocations.
"""

from __future__ import annotations

import re
import shlex
from typing import Any, Dict, Optional
from contextos.commands.models import CommandResponse
from contextos.commands.service import ContextOSCommandService


class AISlashCommandParser:
    def __init__(self, service: Optional[ContextOSCommandService] = None):
        self.service = service or ContextOSCommandService()
        self._current_subagents_authorized: bool = False

    def parse_and_execute(self, input_text: str, is_direct_user_message: bool = True) -> CommandResponse:
        clean_text = input_text.strip()

        # Check for quoted text injection attempt (e.g. contains quotes surrounding /subagents)
        has_quotes = bool(re.search(r'["\'`].*?/subagents.*?["\'`]', clean_text))
        if has_quotes or not clean_text.startswith(("/",)):
            return CommandResponse(
                success=False,
                command="unknown",
                error="No valid command found in prompt; embedded or quoted commands are rejected.",
                data={"subagents_authorized": False}
            )

        # Handle explicit /subagents authorization command
        if clean_text.startswith("/subagents"):
            if not is_direct_user_message:
                return CommandResponse(
                    success=False,
                    command="subagents",
                    error="Unauthorized: /subagents must be issued directly by the user, not by agents or tools.",
                    data={"subagents_authorized": False}
                )

            # Strict line start check
            if not re.match(r"^/subagents(\s|$)", clean_text):
                return CommandResponse(
                    success=False,
                    command="subagents",
                    error="Malformed /subagents command.",
                    data={"subagents_authorized": False}
                )

            request = clean_text[len("/subagents"):].strip().strip('"')
            return self.service.execute("execute", {"request": request, "subagents": True}, caller="ai")

        # Handle /ctx commands
        if clean_text == "/ctx":
            resp = self.service.execute(command="help", params={}, caller="ai")
            resp.data["subagents_authorized"] = False
            return resp

        match = re.match(r"^/ctx\s+([a-zA-Z0-9_\-]+)(.*)", clean_text)
        if not match:
            return CommandResponse(
                success=False,
                command="unknown",
                error="Unrecognized slash command syntax. Expected '/ctx <command>' or '/subagents'.",
                data={"subagents_authorized": False}
            )

        cmd_name = match.group(1).lower()
        remainder = match.group(2).strip()

        # Share argparse types, flags and aliases with the terminal interface.
        from contextos.commands.cli.dispatcher import CLICommandDispatcher
        positional = {"execute": "--request", "plan": "--request", "search": "--query", "resume": "--id"}
        try:
            tokens = shlex.split(remainder)
            normalized = []
            for token in tokens:
                if "=" in token and token.split("=", 1)[0] in {"project_id", "chat_id", "task_id", "execution_id", "query", "request", "mode", "top_k", "max_tokens", "stage", "next_action"}:
                    key, value = token.split("=", 1)
                    normalized.extend(["--" + key.replace("_", "-"), value])
                else:
                    normalized.append(token)
            if normalized and not normalized[0].startswith("--") and cmd_name in positional:
                normalized.insert(0, positional[cmd_name])
            parser = CLICommandDispatcher(service=self.service).build_parser()
            import contextlib, io
            with contextlib.redirect_stderr(io.StringIO()):
                args = vars(parser.parse_args([cmd_name, *normalized]))
            command = args.pop("command")
            command = {"recover": "resume", "init-project": "init", "create-checkpoint": "checkpoint"}.get(command, command)
            if not is_direct_user_message and (args.get("subagents") or command not in {"help", "status", "version", "tools", "agents"}):
                raise ValueError("Command requires direct user authorization")
            return self.service.execute(command, args, caller="ai")
        except (ValueError, SystemExit) as exc:
            return CommandResponse(success=False, command=cmd_name, error=f"Invalid command arguments: {exc}")
