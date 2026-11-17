import pytest
import time
from pathlib import Path

def test_context_budget_allocation_and_token_estimation():
    from contextos.context.budget import ContextBudget

    budget = ContextBudget(max_tokens=8000, threshold=0.8)
    assert budget.max_tokens == 8000
    assert budget.alert_threshold_tokens == 6400

    # Token estimation
    text = "ContextOS cognitive context and memory orchestration engine."
    tokens = budget.estimate_tokens(text)
    assert tokens > 0
    assert tokens < len(text)

    # Allocation check
    allocations = budget.calculate_allocations(current_tokens=5000)
    assert "active_state" in allocations
    assert "user_instructions" in allocations
    assert budget.is_over_threshold(current_tokens=7000) is True
    assert budget.is_over_threshold(current_tokens=3000) is False

def test_deterministic_pruner_priority_preservation():
    from contextos.context.pruner import DeterministicPruner
    from contextos.models.entities import Message, ProjectFact
    from contextos.models.enums import SourceType

    pruner = DeterministicPruner(max_tokens=500)

    # Items across different priorities
    user_instruction = Message(
        message_id="m-user",
        chat_id="c-1",
        sequence_number=1,
        role="user",
        content="CRITICAL INSTRUCTION: Implement strict WAL mode and never disable foreign keys.",
        timestamp=time.time(),
    )
    constraint = "Hard constraint: Zero external cloud API calls"
    active_state = {"current_stage": "phase_3_context", "pending": ["pruner.py"]}
    low_relevance_tool_output = "VERBOSE DEBUG LOG: " + ("x" * 2000)

    context_payload = {
        "user_instructions": [user_instruction.content],
        "constraints": [constraint],
        "active_state": active_state,
        "tool_logs": [low_relevance_tool_output],
        "supporting_knowledge": ["Optional historical note from last month: explored other options."],
    }

    pruned = pruner.prune_context(context_payload)

    # Core non-negotiable principle: instructions and constraints must never be dropped
    assert "CRITICAL INSTRUCTION" in " ".join(pruned["user_instructions"])
    assert "Zero external cloud API calls" in " ".join(pruned["constraints"])
    assert pruned["active_state"] == active_state
    # Verbose tool logs must be pruned or compressed
    assert len(pruned.get("tool_logs", [])) == 0 or len(pruned["tool_logs"][0]) < len(low_relevance_tool_output)

def test_progressive_context_loading_stages(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.memory.chat_memory import ChatMemoryEngine
    from contextos.memory.project_memory import ProjectMemoryEngine
    from contextos.context.manager import ContextManager
    from contextos.models.enums import SourceType

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    proj_id = "proj-context-test"
    chat_id = "chat-ctx-01"
    runner.initialize_project(proj_id)

    chat_engine = ChatMemoryEngine(db_manager=db_mgr)
    chat_engine.register_chat(proj_id, chat_id, title="Progressive Context Chat")
    proj_engine = ProjectMemoryEngine(db_manager=db_mgr)
    proj_engine.register_project(proj_id, "Progressive Project")

    # Ingest conversation & facts
    m1 = chat_engine.record_message(proj_id, chat_id, "user", "Need progressive context loading implemented.")
    m2 = chat_engine.record_message(proj_id, chat_id, "assistant", "I will set up stages 1 through 6.")
    f1 = proj_engine.record_fact(
        proj_id,
        "Architecture mandates 6 progressive loading stages",
        category="architecture",
        source_type=SourceType.VERIFIED_FACT,
    )

    ctx_mgr = ContextManager(db_manager=db_mgr)

    # Stage 1: Current conversation only
    ctx_stage_1 = ctx_mgr.build_working_context(proj_id, chat_id, stage=1)
    assert len(ctx_stage_1["messages"]) == 2
    assert "project_facts" not in ctx_stage_1 or len(ctx_stage_1["project_facts"]) == 0

    # Stage 3: Includes project facts
    ctx_stage_3 = ctx_mgr.build_working_context(proj_id, chat_id, stage=3)
    assert len(ctx_stage_3["messages"]) == 2
    assert len(ctx_stage_3["project_facts"]) >= 1
    assert "6 progressive loading stages" in ctx_stage_3["project_facts"][0]["content"]

def test_loss_aware_summarizer_validation():
    from contextos.context.summarizer import LossAwareSummarizer
    from contextos.models.entities import Message

    summarizer = LossAwareSummarizer()
    messages = [
        Message(message_id="m1", chat_id="c1", sequence_number=1, role="user", content="Deploy the backend on port 8080 with TLS."),
        Message(message_id="m2", chat_id="c1", sequence_number=2, role="assistant", content="Configured port 8080 and generated TLS certs."),
    ]

    summary_record = summarizer.create_summary(
        chat_id="c1",
        messages=messages,
        active_constraints=["TLS required", "Port 8080"],
    )

    assert summary_record.summary_text != ""
    assert "TLS" in summary_record.summary_text or "8080" in summary_record.summary_text
    assert summary_record.version == 1
    # Verify summary preserves critical constraints
    is_valid = summarizer.validate_summary(summary_record, ["TLS required", "Port 8080"])
    assert is_valid is True
