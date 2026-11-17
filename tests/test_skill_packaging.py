import pytest
from pathlib import Path

def test_skill_assets_integrity():
    skill_dir = Path("skill")
    assert (skill_dir / "SKILL.md").exists()

    # Check 10 protocol references
    expected_references = [
        "cognition-protocol.md",
        "execution-modes.md",
        "memory-architecture.md",
        "context-management.md",
        "retrieval-protocol.md",
        "sequential-execution.md",
        "checkpoint-recovery.md",
        "verification-engine.md",
        "memory-integrity.md",
        "security-protocol.md",
    ]
    ref_files = [f.name for f in (skill_dir / "references").glob("*.md")]
    for ref in expected_references:
        assert ref in ref_files, f"Missing reference: {ref}"

    # Check 6 templates
    expected_templates = [
        "project-state.md",
        "chat-state.md",
        "task-plan.md",
        "decision-log.md",
        "checkpoint.yaml",
        "memory-record.yaml",
    ]
    template_files = [f.name for f in (skill_dir / "templates").glob("*")]
    for tmpl in expected_templates:
        assert tmpl in template_files, f"Missing template: {tmpl}"

    # Check 7 scripts
    expected_scripts = [
        "initialize_database.py",
        "context_pruner.py",
        "memory_validator.py",
        "state_validator.py",
        "token_estimator.py",
        "archive_manager.py",
        "backup_manager.py",
    ]
    script_files = [f.name for f in (skill_dir / "scripts").glob("*.py")]
    for script in expected_scripts:
        assert script in script_files, f"Missing script: {script}"

def test_skill_scripts_execution(tmp_path):
    import subprocess
    import sys

    # Test initialize_database.py
    res = subprocess.run(
        [sys.executable, "skill/scripts/initialize_database.py", "--root", str(tmp_path), "--project", "test-proj"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0
    assert "Initialized" in res.stdout or "success" in res.stdout.lower()

    # Test token_estimator.py
    res_tok = subprocess.run(
        [sys.executable, "skill/scripts/token_estimator.py", "--text", "Sample text for ContextOS token estimation."],
        capture_output=True,
        text=True,
    )
    assert res_tok.returncode == 0
    assert "Tokens:" in res_tok.stdout
