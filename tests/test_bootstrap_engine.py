import pytest
from pathlib import Path

def test_zero_friction_bootstrap_idempotence(tmp_path: Path):
    from contextos.bootstrap.engine import BootstrapEngine

    engine = BootstrapEngine(root_dir=tmp_path)

    # 1. Fresh bootstrap
    result1 = engine.run(project_id="test-bootstrap-proj", name="Bootstrap Test")
    assert result1.success is True
    assert (tmp_path / "contextos" / "manifest.json").exists()
    assert (tmp_path / "contextos" / "projects" / "test-bootstrap-proj" / "project.sqlite").exists()

    # 2. Repeated bootstrap on existing workspace (Idempotent, non-destructive)
    result2 = engine.run(project_id="test-bootstrap-proj", name="Bootstrap Test")
    assert result2.success is True
    assert result2.existing_detected is True
    assert result2.data_preserved is True

    # 3. Integrity verification of bootstrapped installation
    status = engine.verify_installation()
    assert status["healthy"] is True
    assert status["capabilities_count"] >= 5
    assert status["tools_count"] >= 5
    assert status["agents_count"] == 9
