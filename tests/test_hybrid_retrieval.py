import pytest
import time
from pathlib import Path

def test_local_embeddings_service(tmp_path):
    from contextos.retrieval.embeddings import LocalEmbeddingService

    service = LocalEmbeddingService(model_id="BAAI/bge-small-en-v1.5", cache_dir=str(tmp_path / "cache"))
    vec = service.embed_query("ContextOS memory retrieval")
    assert isinstance(vec, list)
    assert len(vec) == 384
    assert all(isinstance(x, float) for x in vec)

def test_fts5_lexical_search(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.retrieval.fts import FTS5Searcher

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    proj_id = "proj-fts-test"
    runner.initialize_project(proj_id)

    searcher = FTS5Searcher(db_manager=db_mgr)
    searcher.initialize_tables(proj_id)

    # Index technical terms & specific error messages
    searcher.index_fact(
        project_id=proj_id,
        fact_id="fact-1",
        category="architecture",
        content="Configured SQLite with PRAGMA journal_mode = WAL and synchronous = NORMAL.",
    )
    searcher.index_fact(
        project_id=proj_id,
        fact_id="fact-2",
        category="networking",
        content="HTTP 504 Gateway Timeout observed on external upstream proxy.",
    )

    # Exact technical term search
    results = searcher.search(project_id=proj_id, query="PRAGMA journal_mode")
    assert len(results) >= 1
    assert results[0]["id"] == "fact-1"

    # Specific error code search
    err_results = searcher.search(project_id=proj_id, query="504 Gateway Timeout")
    assert len(err_results) >= 1
    assert err_results[0]["id"] == "fact-2"

def test_vector_search_with_sqlite_vec(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.retrieval.embeddings import LocalEmbeddingService
    from contextos.retrieval.vector import VectorSearcher

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    proj_id = "proj-vec-test"
    runner.initialize_project(proj_id)

    emb_service = LocalEmbeddingService(cache_dir=str(tmp_path / "cache"))
    vec_searcher = VectorSearcher(db_manager=db_mgr, embedding_service=emb_service)
    vec_searcher.initialize_tables(proj_id)

    # Insert items with semantic embeddings
    vec_searcher.index_item(
        project_id=proj_id,
        item_id="item-db",
        text="Relational database storage engine running with transactional write-ahead logs",
    )
    vec_searcher.index_item(
        project_id=proj_id,
        item_id="item-ui",
        text="Frontend user interface components styled with modern responsive CSS grid",
    )

    # Semantic query without exact keyword matches
    results = vec_searcher.search(
        project_id=proj_id,
        query="database persistence transactions",
        top_k=2,
    )
    assert len(results) >= 1
    assert results[0]["id"] == "item-db"

def test_hybrid_retrieval_ranking(tmp_path):
    from contextos.storage.db import DatabaseManager
    from contextos.storage.migrations import MigrationRunner
    from contextos.memory.project_memory import ProjectMemoryEngine
    from contextos.retrieval.hybrid import HybridRetrievalEngine
    from contextos.models.enums import SourceType

    db_mgr = DatabaseManager(root_dir=tmp_path)
    runner = MigrationRunner(db_mgr)
    proj_id = "proj-hybrid-test"
    runner.initialize_project(proj_id)

    proj_engine = ProjectMemoryEngine(db_manager=db_mgr)
    proj_engine.register_project(project_id=proj_id, project_name="Hybrid Test")

    # Record verified fact with exact keywords and semantic meaning
    f1 = proj_engine.record_fact(
        project_id=proj_id,
        content="Project uses FastEmbed local ONNX embedding model with BAAI/bge-small-en-v1.5",
        category="architecture",
        source_type=SourceType.VERIFIED_FACT,
        confidence=1.0,
    )
    f2 = proj_engine.record_fact(
        project_id=proj_id,
        content="Docker container configuration for production deployment",
        category="deployment",
        source_type=SourceType.OBSERVED_FACT,
        confidence=0.8,
    )

    hybrid_engine = HybridRetrievalEngine(db_manager=db_mgr)
    hybrid_engine.index_fact(proj_id, f1)
    hybrid_engine.index_fact(proj_id, f2)

    # Hybrid search
    results = hybrid_engine.search(
        project_id=proj_id,
        query="local embeddings FastEmbed",
        top_k=5,
    )

    assert len(results) >= 1
    top = results[0]
    assert top.id == f1.fact_id
    assert "FastEmbed" in top.content
    assert top.score > 0.0
