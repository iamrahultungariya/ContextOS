import pytest
import time
from pathlib import Path

def test_config_loading_and_defaults(tmp_path):
    from contextos.config import load_config, ContextOSConfig

    # Test default configuration loads properly
    cfg = load_config()
    assert isinstance(cfg, ContextOSConfig)
    assert cfg.storage.root_dir is not None
    assert cfg.storage.default_page_size > 0
    assert cfg.models.embedding_model == "BAAI/bge-small-en-v1.5"
    assert cfg.models.embedding_dimensions == 384

def test_enums_completeness():
    from contextos.models.enums import (
        SourceType,
        VerificationStatus,
        ExecutionMode,
        TaskStatus,
        MemoryCategory,
    )

    # Provenance source types specified in Section 5.3
    expected_sources = {
        "user_instruction",
        "verified_fact",
        "observed_fact",
        "ai_inference",
        "assumption",
        "external_reference",
        "outdated_information",
    }
    actual_sources = {e.value for e in SourceType}
    assert expected_sources.issubset(actual_sources)

    # Verification states specified in Section 5.3
    expected_statuses = {"verified", "unverified", "disputed", "superseded", "invalid"}
    actual_statuses = {e.value for e in VerificationStatus}
    assert expected_statuses.issubset(actual_statuses)

    # Execution modes
    assert ExecutionMode.QUICK.value == "quick"
    assert ExecutionMode.DEEP.value == "deep"
    assert ExecutionMode.LONG_HORIZON.value == "long_horizon"

def test_entity_models_validation_and_hashing():
    from contextos.models.entities import (
        Project,
        Chat,
        Message,
        ChatMemory,
        ProjectFact,
        Decision,
        TaskCheckpoint,
        TaskState,
        Artifact,
    )
    from contextos.models.enums import SourceType, VerificationStatus, ExecutionMode, TaskStatus

    # Project entity
    proj = Project(
        project_id="proj-001",
        project_name="ContextOS Project",
        description="Core test project",
        created_at=time.time(),
        updated_at=time.time(),
        status="active",
    )
    assert proj.project_id == "proj-001"

    # Message entity with content hashing
    msg = Message(
        message_id="msg-001",
        chat_id="chat-001",
        sequence_number=1,
        role="user",
        content="Initialize ContextOS storage infrastructure",
        timestamp=time.time(),
        message_type="user_message",
    )
    assert msg.content_hash is not None
    assert len(msg.content_hash) == 64  # SHA-256

    # Project fact with provenance
    fact = ProjectFact(
        fact_id="fact-001",
        project_id="proj-001",
        category="architecture",
        content="SQLite configured in WAL mode",
        source_type=SourceType.VERIFIED_FACT,
        verification_status=VerificationStatus.VERIFIED,
        confidence=1.0,
        source_chat_id="chat-001",
        source_message_id="msg-001",
    )
    assert fact.source_type == SourceType.VERIFIED_FACT
    assert fact.verification_status == VerificationStatus.VERIFIED

    # Decision with superseding reference
    dec = Decision(
        decision_id="dec-002",
        project_id="proj-001",
        chat_id="chat-001",
        decision="Use FastEmbed with BAAI/bge-small-en-v1.5",
        rationale="Lightweight ONNX model running locally without cloud dependency",
        source_reference="msg-001",
        supersedes_decision_id="dec-001",
    )
    assert dec.supersedes_decision_id == "dec-001"

    # Checkpoint entity
    cp = TaskCheckpoint(
        checkpoint_id="chk-001",
        chat_id="chat-001",
        project_id="proj-001",
        task_id="task-1",
        stage_id="stage-1",
        state_json={"status": "in_progress"},
        completed_items=["pyproject.toml"],
        pending_items=["db.py"],
        blockers=[],
        next_action="Implement SQLite DB manager",
    )
    assert "pyproject.toml" in cp.completed_items
