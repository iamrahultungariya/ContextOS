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

            return CommandResponse(
                success=True,
                command="subagents",
                data={
                    "subagents_authorized": True,
                    "scope": "current_execution",
                    "message": "Explicit subagent execution authorized for the current task only."
                }
            )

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

        # Parse key=value or positional parameters
        params: Dict[str, Any] = {}
        if remainder:
            try:
                tokens = shlex.split(remainder)
                for token in tokens:
                    if "=" in token:
                        k, v = token.split("=", 1)
                        params[k] = v
                    elif token.startswith("--"):
                        key = token.lstrip("-")
                        params[key] = True
                    else:
                        params["target"] = token
            except Exception:
                params["raw"] = remainder

        resp = self.service.execute(command=cmd_name, params=params, caller="ai")
        # Ensure subagent authorization is single-task scoped (false for subsequent commands)
        resp.data["subagents_authorized"] = False
        return resp
