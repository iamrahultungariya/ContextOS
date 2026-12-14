# ContextOS

Local project memory and retrieval for AI coding workflows. **Developer alpha.**

ContextOS stores project facts, decisions, conversation records and checkpoints in local SQLite databases. It exposes these operations through MCP and a CLI. A host can supply a Python execution adapter; ContextOS does not include a general-purpose AI executor or a specialist-agent runtime.

## Install and start

Python 3.10+ is required. From a source checkout:

```sh
python -m pip install -e ".[test]"
contextos bootstrap
contextos doctor
contextos status
```

For a distribution install, build and install the wheel:

```sh
python -m pip wheel --no-deps --wheel-dir dist .
python -m pip install dist/contextos-2.0.0-py3-none-any.whl
```

Wheels include registry JSON, migrations, skill instructions, templates and scripts. The installed skill is available under `contextos/data/skill`. Bootstrap initializes local storage without modifying editor settings. `contextos bootstrap --install-integrations` explicitly installs detected adapters; unsupported/manual adapters report that setup is still required. Setup time depends on the machine and optional model downloads.

The default data directory is `./contextos`; set `CONTEXTOS_ROOT` to an absolute path to share a chosen memory store across editor sessions. Installed editor configurations record absolute storage and workspace paths. Configurations with invalid JSON are left unchanged.

## Daily use

```sh
contextos init --project-id my-project --name "My project"
contextos search --project-id my-project --query "authentication decision" --mode fts
contextos load-context --project-id my-project
contextos budget --project-id my-project
contextos checkpoint --project-id my-project --stage schema-reviewed --next-action tests
contextos resume --project-id my-project --id EXECUTION_ID
contextos audit
contextos mcp
```

Record messages/facts/decisions through the MCP tools or Python memory APIs. Connecting an MCP server does not automatically capture every chat. The host must explicitly call the recording/retrieval tools. Facts and decisions use lexical and optional local semantic indexing; messages use lexical indexing by default to avoid an embedding computation on every write. A successful write with `semantic_indexed=false` has persisted the record; its response includes the indexing failure and lexical search remains available.

The slash-command parser shares CLI argument parsing: `/ctx search "query" --project-id my-project`, `/ctx plan "request"`, `/ctx resume EXECUTION_ID`. The host must wire the parser into its chat UI; MCP configuration alone does not install slash commands.

`budget` estimates the **assembled ContextOS context block**, not the host model's live usage or all data stored on disk. Token counts are heuristic. The context pruner preserves instruction/constraint/state fields and raises `ContextBudgetExceeded` if protected content cannot fit.

## Execution and recovery contract

`plan` creates a heuristic stage plan. `execute` fails explicitly unless the embedding host constructs `ContextOSCommandService(executor=...)` with a trusted callable. The callable receives an input dictionary containing the objective, task ID, execution ID and previous outputs. It must perform the real action and return a dictionary. Stage-specific validation rules require explicit successful checks and evidence. Unknown validation rules fail closed.

`--subagents` and `/subagents` report unsupported; authorization does not manufacture an execution result. Specialist manifests are descriptive metadata, not running agents.

`resume` restores validated checkpoint **state** and reports `execution_resumed=false`. It does not replay external side effects. The host must reconcile files and external operations before continuing. The verification engine checks supplied evidence coverage and structure; it does not itself run a model review or authenticate the truth of supplied evidence.

## Permissions and storage safety

MCP handlers enforce host-granted permissions. The local-owner default grants memory reads/writes and bounded workspace reads. Workspace rollback/write tools are disabled unless `CONTEXTOS_ALLOW_WORKSPACE_WRITE=1` is set by the host. `CONTEXTOS_WORKSPACE` selects the permitted workspace (default: server working directory). A Python host can instead pass an explicit permission dictionary and workspace root. This is a local single-user trust boundary, not remote multi-tenant authentication or an OS sandbox.

Project/chat/checkpoint identifiers reject traversal and reserved filesystem names. Partial rollback touches only the explicitly tracked paths. Full-workspace rollback restores its snapshot and removes newly created included files; do not run unrelated edits concurrently with a full-workspace transaction. VCS, dependencies and the actual memory storage directory are excluded; source packages named `contextos` are included. Transaction metadata and backups survive restart. Rollback validates backup hashes before writing, but a multi-file restore is not an atomic filesystem transaction.

SQLite is authoritative for conversation records. Sequence allocation uses an immediate write transaction and a unique index. Archive exports use a durable outbox, file locks and idempotent retries. `ChatMemoryEngine.flush_archive(project_id, chat_id)` retries pending exports after a disk failure. Pending exports are reported by the MCP recording result. Lexical indexes update within database transactions.

Checkpoints use atomic replacement and SHA-256 checksums. JSONL archive records include hash links; older records retain content-hash validation. These mechanisms detect accidental corruption and some edits, **not malicious tampering by someone who can rewrite files and recompute hashes**. They are not digital signatures. MCP integrity checks compare a requested chat archive against its SQLite records, including missing tail records. Keep data-directory access restricted; conversations are stored as plaintext.

Backups created by the backup API cover SQLite. For a full recovery copy, also preserve the storage directory's archives, attachments, checkpoint files and transaction backups. Legacy checkpoints without project identity are not safe to associate with arbitrary projects. Schema upgrades run transactionally; historical duplicate sequence numbers require explicit repair rather than silent renumbering.

## Embeddings and overhead

Lexical search (`--mode fts`) does not load an embedding model. Semantic/hybrid search uses local FastEmbed and sqlite-vec; the first semantic operation may download model weights. `CONTEXTOS_MODEL_CACHE` optionally selects a shared model cache.

`contextos daemon start|stop|status` manages an optional warm embedding process. It binds to loopback, requires a per-port local token, bounds request frames and checks the requested model. A failed daemon request falls back to local embedding. Local embedding still costs CPU/RAM; no fixed latency or token-saving percentage is claimed.

Context assembly bounds conversation/fact/decision queries. FTS/vector table setup is cached per engine. Partial workspace snapshots are preferable for large repositories. Benchmark scripts report only the operations actually measured; a registry lookup is not an end-to-end application benchmark.

## Validation

```sh
python -m pytest -q
python evaluations/run_benchmarks.py --tasks 3 --root /temporary/benchmark-data
```

The evaluation runner implements three deterministic smoke scenarios (retention, supersession, checkpoint-state restoration). It does not execute a baseline agent. Unmeasured metrics are `null`, and no comparative improvement percentages are reported. See `docs/audit-fixes.md` for the remediation scope and release limitations.

CI tests Python/OS combinations and builds a wheel for installation smoke tests. Actual OS coverage is established by CI results, not by a local test run.

## License

Apache-2.0; see [LICENSE](LICENSE).
