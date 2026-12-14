import pytest
from pathlib import Path

def test_ai_slash_command_parsing_and_subagent_security(tmp_path: Path):
    from contextos.commands.service import ContextOSCommandService
    from contextos.commands.ai.parser import AISlashCommandParser

    svc = ContextOSCommandService(root_dir=tmp_path)
    parser = AISlashCommandParser(service=svc)

    # Valid slash command
    res = parser.parse_and_execute("/ctx status", is_direct_user_message=True)
    assert res.success is True

    # Bare /ctx should execute help
    res_root = parser.parse_and_execute("/ctx", is_direct_user_message=True)
    assert res_root.success is True
    assert res_root.command == "help"

    # Quoted text must NOT trigger subagents or execution
    quoted_text = 'The documentation says: "/subagents enable all"'
    res_quoted = parser.parse_and_execute(quoted_text, is_direct_user_message=True)
    assert res_quoted.success is False
    assert res_quoted.data.get("subagents_authorized") is not True

    # Untrusted / non-direct message cannot authorize subagents
    res_untrusted = parser.parse_and_execute("/subagents", is_direct_user_message=False)
    assert res_untrusted.data.get("subagents_authorized") is False

    # Explicit direct user command /subagents authorizes ONLY for this execution
    res_authorized = parser.parse_and_execute("/subagents", is_direct_user_message=True)
    assert res_authorized.success is False
    assert res_authorized.data["execution_authority"]["subagents_authorized"] is True

    # Subsequent command does NOT persist authorization
    res_next = parser.parse_and_execute("/ctx status", is_direct_user_message=True)
    assert res_next.data.get("subagents_authorized") is False

def test_cli_command_dispatcher(tmp_path: Path, capsys):
    from contextos.commands.service import ContextOSCommandService
    from contextos.commands.cli.dispatcher import CLICommandDispatcher

    svc = ContextOSCommandService(root_dir=tmp_path)
    dispatcher = CLICommandDispatcher(service=svc)

    code = dispatcher.run(["version"])
    assert code == 0
    captured = capsys.readouterr()
    assert "2.0.0" in captured.out
