import pytest
import time
from pathlib import Path

def test_chat_memory_engine_isolation_and_archiving(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.memory.chat_memory import ChatMemoryEngine
    from contextos.models.entities import Message
    from contextos.models.enums import MemoryCategory

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    runner.initialize_all()

    proj_id = "proj-chat-test"
    chat_id = "chat-01"
    runner.initialize_project(proj_id)

    engine = ChatMemoryEngine(db_manager=db_mgr)
    engine.register_chat(project_id=proj_id, chat_id=chat_id, title="Test Chat")

    # Record messages
    msg1 = engine.record_message(
        project_id=proj_id,
        chat_id=chat_id,
        role="user",
        content="Please implement the authentication service with JWT.",
    )
    msg2 = engine.record_message(
        project_id=proj_id,
        chat_id=chat_id,
        role="assistant",
        content="I will implement JWT auth with 15-minute token expiry.",
    )

    assert msg1.sequence_number == 1
    assert msg2.sequence_number == 2
    assert msg1.content_hash != ""

    # Record chat memory items
    mem1 = engine.save_chat_memory(
        project_id=proj_id,
        chat_id=chat_id,
        content="JWT auth requires 15-minute token expiry",
        category=MemoryCategory.REQUIREMENT.value,
        source_message_id=msg2.message_id,
        confidence=1.0,
        importance=0.9,
    )

    memories = engine.list_chat_memories(project_id=proj_id, chat_id=chat_id)
    assert len(memories) == 1
    assert memories[0].content == mem1.content

    # Verify messages retrievable
    retrieved_msgs = engine.get_messages(project_id=proj_id, chat_id=chat_id)
    assert len(retrieved_msgs) == 2
    assert retrieved_msgs[0].content == msg1.content

    # Verify JSONL archive was also populated
    archive_file = tmp_path / "projects" / proj_id / "archive" / f"{chat_id}.jsonl"
    assert archive_file.exists()

def test_project_memory_engine_and_cross_chat_shared_truth(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.memory.project_memory import ProjectMemoryEngine
    from contextos.models.enums import SourceType, VerificationStatus, MemoryCategory

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    proj_id = "proj-shared-truth"
    runner.initialize_project(proj_id)

    engine = ProjectMemoryEngine(db_manager=db_mgr)
    engine.register_project(project_id=proj_id, project_name="Shared Truth System")

    # Chat 001 adds an architecture fact
    fact1 = engine.record_fact(
        project_id=proj_id,
        content="Backend built on FastAPI and SQLite WAL mode",
        category=MemoryCategory.ARCHITECTURE.value,
        source_chat_id="chat-001",
        source_type=SourceType.VERIFIED_FACT,
        confidence=1.0,
    )

    # Chat 002 adds a decision
    dec1 = engine.record_decision(
        project_id=proj_id,
        chat_id="chat-002",
        decision="Use FastEmbed for local vector embeddings",
        rationale="Eliminate external cloud API dependencies and latency",
    )

    # Chat 003 retrieves shared project memory
    facts = engine.list_facts(project_id=proj_id)
    decisions = engine.list_decisions(project_id=proj_id)

    assert len(facts) == 1
    assert facts[0].content == fact1.content
    assert facts[0].source_chat_id == "chat-001"

    assert len(decisions) == 1
    assert decisions[0].decision == dec1.decision
    assert decisions[0].chat_id == "chat-002"

def test_global_memory_engine_and_promotion(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.memory.global_memory import GlobalMemoryEngine

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    runner.initialize_all()

    global_engine = GlobalMemoryEngine(db_manager=db_mgr)

    # Store global preference
    global_engine.set_preference("editor_mode", "vim", "User preferred editor mode")
    pref = global_engine.get_preference("editor_mode")
    assert pref == "vim"

    # Store global knowledge
    k_id = global_engine.add_knowledge(
        category="best_practices",
        title="SQLite WAL",
        content="Always set PRAGMA synchronous = NORMAL with WAL mode for optimal performance.",
    )
    knowledge_list = global_engine.list_knowledge(category="best_practices")
    assert len(knowledge_list) == 1
    assert knowledge_list[0].title == "SQLite WAL"

def test_memory_integrity_and_contradiction_supersession(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.memory.project_memory import ProjectMemoryEngine
    from contextos.memory.integrity import MemoryIntegrityEngine
    from contextos.models.enums import SourceType, VerificationStatus

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    proj_id = "proj-integrity"
    runner.initialize_project(proj_id)

    proj_engine = ProjectMemoryEngine(db_manager=db_mgr)
    proj_engine.register_project(project_id=proj_id, project_name="Integrity System")
    integrity_engine = MemoryIntegrityEngine(db_manager=db_mgr)

    # Fact 1: Old fact
    old_fact = proj_engine.record_fact(
        project_id=proj_id,
        content="Project uses React Router for frontend navigation",
        category="architecture",
        source_type=SourceType.VERIFIED_FACT,
        confidence=1.0,
    )

    # Detect contradiction / supersede old fact with Fact 2
    new_fact = integrity_engine.supersede_fact(
        project_id=proj_id,
        old_fact_id=old_fact.fact_id,
        new_content="Project migrated to Next.js App Router for frontend navigation",
        source_chat_id="chat-005",
        reason="Architecture modernization decision in RFC-04",
    )

    # Verify old fact status is superseded
    updated_old = proj_engine.get_fact(project_id=proj_id, fact_id=old_fact.fact_id)
    assert updated_old.verification_status == VerificationStatus.SUPERSEDED
    assert updated_old.status == "superseded"

    # Verify new fact is active and verified
    assert new_fact.verification_status == VerificationStatus.VERIFIED
    assert new_fact.status == "active"

    # Check relation recorded
    relations = integrity_engine.get_relations(project_id=proj_id, memory_id=new_fact.fact_id)
    assert len(relations) >= 1
    assert relations[0].source_memory_id == new_fact.fact_id
    assert relations[0].target_memory_id == old_fact.fact_id
    assert relations[0].relation_type == "supersedes"
