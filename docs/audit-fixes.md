# ContextOS release review | 14 December 2026

**Recommend a developer alpha for local project memory. Hold a paid production release.** The strongest use case is carrying decisions, constraints and recovery state between tools. For a known Git keyword, use Git.

## A real repository handoff

A developer taking over the daemon work asks which files changed. Commit 3ecf99f includes the embedding client, daemon, dispatcher, checkpoint changes and tests. ContextOS returned the entire matching record. The compact search request took 29 tokens and the response took 169. A filtered Git lookup took 28 plus 104. Providing all 50 commit subjects and changed paths took 2,899 tokens before any command overhead.

| Search term | Target commit | Filtered Git with call | ContextOS with call | Full target in top 3 |
|---|---|---:|---:|---|
| daemon | 3ecf99f | 132 | 198 | Yes |
| permission | 7ba2056 | 67 | 135 | Yes |
| checkpoint | fae3625 | 239 | 409 | Yes |
| bootstrap | 97878ac | 116 | 236 | Yes |
| authorization | 7ba2056 | 64 | 130 | No for both |

The last query deliberately uses different terminology. It surfaced a different authorization gate. FTS needs the right vocabulary. These examples test record retrieval only. They do not establish answer quality or general recall.

For four separate sessions with the first four questions, resending the history costs 4 x 2,899 = 11,596 tokens. Indexed retrieval costs 978 (91.6% fewer). Filtered Git costs 554 (ContextOS adds 424, or 76.5%). In a single session that already has the history, reusing it can avoid further tool calls.

Project setup, chat registration and 50 model-mediated writes would add 6,388 serialized tokens. Total with those writes is 7,366 versus 11,596 (36.5% fewer). At the observed average lookup size, break-even against repeated full history is the third session. Local programmatic ingestion can avoid sending those write payloads to the model. In this run 50 writes including payload counting took 5.21 seconds, stored files occupied 665,249 bytes, and median in-process lexical lookup times were 27.91-28.61 ms across five terms (11 runs each). No embedding model ran.

### Measurement boundaries

Run from the full Git checkout with ContextOS installed and tiktoken==0.14.0 using 'python evaluations/token_case.py'. See [raw results](../evaluations/token_case.json). The script pins the Git revision and uses temporary storage. Random IDs, timestamps and local load can change counts or timings. It counts o200k_base tokens in real handler payloads with compact JSON and models a shell tool call plus plain text Git subject matches. The common question, tool definitions, protocol framing, cache discounts and final answers are excluded. This is a tokenizer measurement, not a provider invoice or a live AI trial.

## Product fit and alternatives

Suppose an engineer decides in chat to keep offline search available when embeddings fail. A second engineer can retrieve the recorded reason from another MCP client even when no commit mentions it. This requires explicit capture, the same storage root and project identity. A checkpoint can help inspect the last verified state. This example is illustrative.

- [Claude-Mem](https://github.com/thedotmack/claude-mem) competes directly with automatic session capture, compression and context injection across coding tools. Manual recording is a usability disadvantage here.
- [Claude Code memory](https://code.claude.com/docs/en/memory) already provides project instructions and automatic memory for Claude users. Single-editor users may have little incentive to install another service.
- [Graphiti](https://github.com/getzep/graphiti) targets applications building agent memory with evolving knowledge graphs. ContextOS offers a local SQLite workflow for developers.

These are feature comparisons. No competing product was benchmarked. Before a paid release, compare native memory, targeted search and ContextOS on recurring tasks with real users. Track correct decisions recovered, time to resume, stale answers and actual billed usage including capture and tool schemas.

## Remediation and deployment

- Scoped rollback to tracked files, separated snapshot metadata from file contents, added restart and integrity checks. Workspace writes via MCP require explicit opt-in. Editor configuration changes are also opt-in.
- Added schema v2 sequencing, archive recovery, atomic writes, lexical message indexing and bounded context queries. Semantic indexing failures are surfaced. Optional local embeddings add startup, CPU and RAM costs.
- Corrected CLI parsing, permissions, recovery status and execution reporting. Execution needs a host adapter. Recovery restores state without replaying external actions. Specialist agent execution remains unavailable.
- Bundled migrations, registry data and skill assets. Removed unsupported comparative benchmark claims.
- Before upgrading an existing store, stop writers, back up the entire storage directory, point CONTEXTOS_ROOT at that store and run 'contextos migrate' then 'contextos audit'. Duplicate legacy sequence numbers require manual reconciliation. Local messages are plaintext.

Local Windows Python 3.14.5 verification passed 116 tests and three deterministic scenarios covering retention, supersession and recovery. The wheel installed in a separate environment sharing existing dependencies. Bootstrap, CLI, checkpoint alias and MCP stdio checks passed. Clean dependency resolution, other OS versions, prolonged load and real editor adoption remain unverified.
