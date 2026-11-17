# Retrieval Protocol

ContextOS provides a tri-tier hybrid retrieval engine:

## 1. Structured SQL Retrieval
- For exact IDs, categories, date ranges, and version lineage.
- Enforces project boundaries: `WHERE project_id = ? AND status = 'active'`.

## 2. Lexical FTS5 Retrieval
- SQLite FTS5 virtual tables (`fts_project_facts`, `fts_messages`, `fts_decisions`).
- Best for exact symbols, function signatures, file paths, and error codes.
- Ranked using BM25.

## 3. Semantic Vector Retrieval
- Local CPU embeddings via `fastembed` (`BAAI/bge-small-en-v1.5`, 384 dimensions).
- Managed via `sqlite-vec` virtual table (`vec_memories USING vec0`).
- Best for conceptual similarity and natural language queries.

## 4. Hybrid Reciprocal Rank Fusion (RRF)
- Blends lexical and semantic ranks:
  $$RRF(d) = \sum_{m \in M} \frac{w_m}{60 + \text{rank}_m(d)} \times \text{confidence}$$
- Provenance confidence multiplier ensures verified facts outrank unverified inferences.
