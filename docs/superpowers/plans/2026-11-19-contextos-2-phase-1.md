# ContextOS 2.0 Phase 1: Bootstrap & Discovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Phase 1 (Bootstrap & Discovery) of ContextOS 2.0, delivering zero-friction idempotent initialization, machine-readable capability and tool registries, specialist agent manifests, AI platform adapters (Claude Desktop, Cursor, Claude Code CLI, Antigravity), and a unified shared command service backing both CLI and AI slash commands.

**Architecture:** A native-first, local-first architecture extending `src/contextos/`. A shared command service (`src/contextos/commands/service.py`) acts as the single source of truth for both the CLI dispatcher and AI slash-command parser (`/ctx` and `/subagents`). Core registries (`capabilities`, `tools`, `agents`) provide machine-readable metadata and lazy loading under 10ms. The `BootstrapEngine` executes a 13-step idempotent initialization with automated adapter configuration and integrity manifests.

**Tech Stack:** Python 3.10+, Pydantic v2, PyYAML, SQLite 3 (WAL mode), `sqlite-vec`, `fastembed`, pytest.

**Spec:** ContextOS 2.0 Technical Specification (Sections 1, 2, 5, 9, 10, 11, 12, 18, 19, 20, 22 Phase 1).

## Global Constraints

- **Absolute Subagent Policy:** `subagents_enabled = false` by default. Only an explicit user-issued `/subagents` command authorizes subagents for the current execution.
- **Backward Compatibility:** All existing 34 tests across memory, storage, retrieval, execution, and MCP must continue passing without breaking changes.
- **Unified Services:** CLI commands and AI slash commands must invoke the exact same underlying service methods; no duplicated business logic.
- **Fail-Closed Permissions:** Capability, tool, and agent checks must fail closed. Untrusted strings, quoted text, and tool responses must never grant authorization.
- **Local-Only Operation:** Zero external network calls or cloud services required for bootstrap, registry lookups, or health checks.

## Review Focus

1. **Idempotent Initialization:** Running `contextos init` repeatedly on an existing workspace must update manifests and configs without corrupting or deleting existing SQLite data, JSONL archives, or Markdown snapshots.
2. **Quoted/Embedded Slash Command Injection:** An untrusted text containing `"/subagents"` (e.g. inside a docstring, quoted markdown, or simulated agent message) must be rejected and must not flip `subagents_authorized` to true.
3. **AI Adapter Config Preservation:** Modifying client configs (e.g. `claude_desktop_config.json` or `.cursor/mcp.json`) must preserve existing third-party servers and create a `.bak` backup file before writing.
4. **Registry Caching and Lookup Latency:** Capability and tool lookups must be cached in-memory and execute in under 10ms without disk I/O on repeated reads.
5. **Manifest Tamper & Health Detection:** `contextos doctor` must detect missing dependencies, corrupted manifests, or broken storage directories and return a non-zero exit code with actionable diagnosis.

---

### Task 1: Installation Manifest & State Diagnostics

**Files:**
- Create: `src/contextos/manifest.py`
- Test: `tests/test_manifest_diagnostics.py`

**Interfaces:**
- Consumes: `src/contextos/storage/db.py` (DatabaseManager)
- Produces: `InstallationManifest` (pydantic model), `ManifestManager` with `load_manifest(path: Path) -> InstallationManifest`, `create_manifest(...) -> InstallationManifest`, `verify_integrity(manifest: InstallationManifest) -> Dict[str, Any]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_manifest_diagnostics.py
import pytest
from pathlib import Path

def test_manifest_lifecycle_and_integrity(tmp_path: Path):
    from contextos.manifest import ManifestManager, InstallationManifest

    mgr = ManifestManager(root_dir=tmp_path)
    manifest = mgr.initialize_manifest(
        project_id="test-proj",
        version="2.0.0",
        adapters_installed=["claude_desktop", "cursor"]
    )
    assert isinstance(manifest, InstallationManifest)
    assert manifest.project_id == "test-proj"
    assert manifest.version == "2.0.0"
    assert manifest.manifest_hash is not None

    # Verify integrity
    check = mgr.verify_integrity(manifest)
    assert check["valid"] is True
    assert check["tampered"] is False

    # Corrupt a field and verify detection
    manifest.version = "9.9.9"
    tampered_check = mgr.verify_integrity(manifest)
    assert tampered_check["valid"] is False
    assert tampered_check["tampered"] is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_manifest_diagnostics.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.manifest'`

- [ ] **Step 3: Implement `ManifestManager` and `InstallationManifest` in `src/contextos/manifest.py`**

Implement Pydantic models `AdapterRecord`, `InstallationManifest` (with `created_at`, `updated_at`, `os_info`, `python_version`, `schema_version`, `adapters`, `checksums`, `manifest_hash`), and `ManifestManager` which computes SHA-256 over canonicalized JSON representation excluding the hash field itself.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_manifest_diagnostics.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/manifest.py tests/test_manifest_diagnostics.py
git commit -m "feat(manifest): implement installation manifest and integrity verifier"
```

---

### Task 2: Machine-Readable Capability Registry & Discovery Engine

**Files:**
- Create: `src/contextos/capabilities/models.py`
- Create: `src/contextos/capabilities/registry.py`
- Create: `src/contextos/capabilities/default_capabilities.json`
- Test: `tests/test_capability_registry.py`

**Interfaces:**
- Consumes: `pydantic`, `json`
- Produces: `Capability` (model), `CapabilityRegistry` with `register(capability: Capability)`, `get(id: str) -> Optional[Capability]`, `list_capabilities() -> List[Capability]`, `get_compact_summary() -> str`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_capability_registry.py
import pytest
from pathlib import Path

def test_capability_registry_load_and_compact_summary(tmp_path: Path):
    from contextos.capabilities.registry import CapabilityRegistry
    from contextos.capabilities.models import Capability

    reg = CapabilityRegistry()
    reg.load_defaults()

    cap = reg.get("memory.search")
    assert cap is not None
    assert cap.enabled is True
    assert cap.interface == "internal"

    # Verify native execution is enabled, subagents explicitly disabled
    native_cap = reg.get("orchestration.native")
    assert native_cap is not None
    assert native_cap.enabled is True

    subagent_cap = reg.get("orchestration.subagents")
    assert subagent_cap is not None
    assert subagent_cap.enabled is False
    assert subagent_cap.activation == "explicit_user_command"

    # Compact summary for token efficiency
    summary = reg.get_compact_summary()
    assert isinstance(summary, str)
    assert len(summary) < 500  # Must be compact (<500 chars)
    assert "memory.search" in summary
    assert "orchestration.native" in summary
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_capability_registry.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.capabilities'`

- [ ] **Step 3: Implement `CapabilityRegistry` in `src/contextos/capabilities/`**

Create `src/contextos/capabilities/models.py` with `Capability` model (`id`, `name`, `description`, `enabled`, `interface`, `activation`, `input_schema`, `output_schema`). Create `default_capabilities.json` declaring `memory.search`, `memory.record`, `execution.plan`, `orchestration.native`, and `orchestration.subagents`. Implement `CapabilityRegistry` with in-memory caching and formatted compact summary.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_capability_registry.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/capabilities/ tests/test_capability_registry.py
git commit -m "feat(capabilities): implement capability registry and compact discovery engine"
```

---

### Task 3: Tool Registry & Tool Intelligence

**Files:**
- Create: `src/contextos/tools/models.py`
- Create: `src/contextos/tools/registry.py`
- Create: `src/contextos/tools/default_tools.json`
- Test: `tests/test_tool_registry.py`

**Interfaces:**
- Consumes: `pydantic`
- Produces: `ToolDeclaration` (model), `ToolRegistry` with `register(tool: ToolDeclaration)`, `get(tool_id: str) -> Optional[ToolDeclaration]`, `list_tools(category: Optional[str] = None) -> List[ToolDeclaration]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_tool_registry.py
import pytest

def test_tool_registry_specifications():
    from contextos.tools.registry import ToolRegistry
    from contextos.tools.models import SideEffectType

    reg = ToolRegistry()
    reg.load_defaults()

    tool = reg.get("memory.search")
    assert tool is not None
    assert tool.category == "retrieval"
    assert tool.side_effect == SideEffectType.READ_ONLY
    assert tool.idempotent is True
    assert tool.timeout_ms > 0

    record_tool = reg.get("memory.record_fact")
    assert record_tool is not None
    assert record_tool.side_effect == SideEffectType.IDEMPOTENT_WRITE

    # Test filtering by category
    retrieval_tools = reg.list_tools(category="retrieval")
    assert len(retrieval_tools) >= 1
    assert all(t.category == "retrieval" for t in retrieval_tools)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_tool_registry.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.tools'`

- [ ] **Step 3: Implement `ToolRegistry` and `ToolDeclaration` in `src/contextos/tools/`**

Create `models.py` defining `SideEffectType` enum (`READ_ONLY`, `IDEMPOTENT_WRITE`, `NON_IDEMPOTENT_WRITE`), `ToolDeclaration` (`tool_id`, `name`, `description`, `category`, `input_schema`, `output_schema`, `side_effect`, `timeout_ms`, `retry_policy`, `idempotent`, `dependencies`). Create `default_tools.json` declaring ContextOS memory, execution, and retrieval tools. Implement `ToolRegistry` with fast dictionary caching and validation.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_tool_registry.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/tools/ tests/test_tool_registry.py
git commit -m "feat(tools): implement machine-readable tool registry and metadata engine"
```

---

### Task 4: Specialist Agent Registry & Manifests

**Files:**
- Create: `src/contextos/agents/models.py`
- Create: `src/contextos/agents/registry.py`
- Create: `src/contextos/agents/manifests/*.json` (9 specialist manifests)
- Test: `tests/test_agent_registry.py`

**Interfaces:**
- Consumes: `pydantic`
- Produces: `AgentManifest` (model), `AgentRegistry` with `register(manifest: AgentManifest)`, `get(agent_id: str) -> Optional[AgentManifest]`, `list_agents() -> List[AgentManifest]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_agent_registry.py
import pytest

def test_agent_registry_specialists():
    from contextos.agents.registry import AgentRegistry

    reg = AgentRegistry()
    reg.load_defaults()

    expected_agents = [
        "planner", "researcher", "architect", "developer",
        "debugger", "tester", "reviewer", "security", "documentation"
    ]
    manifests = reg.list_agents()
    manifest_ids = [m.agent_id for m in manifests]

    for expected in expected_agents:
        assert expected in manifest_ids
        agent = reg.get(expected)
        assert agent is not None
        assert agent.role is not None
        assert isinstance(agent.capabilities, list)
        assert isinstance(agent.permissions, dict)
        assert agent.enabled is True

    # Check researcher permissions
    researcher = reg.get("researcher")
    assert researcher.permissions.get("memory_read") is True
    assert researcher.permissions.get("filesystem_write") is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_agent_registry.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.agents'`

- [ ] **Step 3: Implement `AgentRegistry` and specialist manifests in `src/contextos/agents/`**

Create `models.py` defining `AgentManifest` (`agent_id`, `version`, `display_name`, `role`, `description`, `supported_task_types`, `capabilities`, `permissions`, `input_schema`, `output_contract`, `enabled`, `resource_limits`). Author individual JSON manifests for all 9 specialists (`planner`, `researcher`, `architect`, `developer`, `debugger`, `tester`, `reviewer`, `security`, `documentation`). Implement `AgentRegistry` to load and validate all manifests.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_agent_registry.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/agents/ tests/test_agent_registry.py
git commit -m "feat(agents): implement specialist agent registry and capability manifests"
```

---

### Task 5: AI Platform Integration Adapters

**Files:**
- Create: `src/contextos/integrations/base.py`
- Create: `src/contextos/integrations/claude_desktop.py`
- Create: `src/contextos/integrations/cursor.py`
- Create: `src/contextos/integrations/claude_code.py`
- Create: `src/contextos/integrations/antigravity.py`
- Create: `src/contextos/integrations/cli_adapter.py`
- Create: `src/contextos/integrations/manager.py`
- Test: `tests/test_ai_adapters.py`

**Interfaces:**
- Consumes: `json`, `shutil`, `pathlib`
- Produces: `BaseAIAdapter` (abstract base class), `AdapterManager` with `detect_installed_platforms() -> List[str]`, `install_all(backup: bool = True) -> Dict[str, Any]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_ai_adapters.py
import pytest
import json
from pathlib import Path

def test_claude_desktop_and_cursor_adapters(tmp_path: Path):
    from contextos.integrations.claude_desktop import ClaudeDesktopAdapter
    from contextos.integrations.cursor import CursorAdapter

    config_dir = tmp_path / "claude"
    config_dir.mkdir(parents=True)
    config_file = config_dir / "claude_desktop_config.json"
    config_file.write_text(json.dumps({"mcpServers": {"other_server": {"command": "node"}}}), encoding="utf-8")

    adapter = ClaudeDesktopAdapter(config_path=config_file)
    assert adapter.is_detected() is True

    result = adapter.install(backup=True)
    assert result["success"] is True
    assert (config_dir / "claude_desktop_config.json.bak").exists()

    updated = json.loads(config_file.read_text(encoding="utf-8"))
    assert "contextos" in updated["mcpServers"]
    assert "other_server" in updated["mcpServers"]  # Preserved existing third-party configuration!

    # Cursor adapter
    cursor_dir = tmp_path / ".cursor"
    cursor_dir.mkdir(parents=True)
    cursor_file = cursor_dir / "mcp.json"
    cursor_adapter = CursorAdapter(config_path=cursor_file)
    c_res = cursor_adapter.install(backup=True)
    assert c_res["success"] is True
    assert cursor_file.exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_ai_adapters.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.integrations'`

- [ ] **Step 3: Implement `BaseAIAdapter` and concrete adapters in `src/contextos/integrations/`**

Implement `BaseAIAdapter` with `is_detected() -> bool`, `install(backup: bool = True) -> Dict[str, Any]`, `verify() -> Dict[str, Any]`. Implement `ClaudeDesktopAdapter`, `CursorAdapter`, `ClaudeCodeAdapter`, `AntigravityAdapter`, and `AdapterManager` which orchestrates detection across standard OS paths.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_ai_adapters.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/integrations/ tests/test_ai_adapters.py
git commit -m "feat(integrations): implement AI platform adapters with backup preservation"
```

---

### Task 6: Unified Shared Command Service Layer

**Files:**
- Create: `src/contextos/commands/models.py`
- Create: `src/contextos/commands/service.py`
- Test: `tests/test_command_service.py`

**Interfaces:**
- Consumes: `DatabaseManager`, `CapabilityRegistry`, `ToolRegistry`, `AgentRegistry`, `ManifestManager`
- Produces: `ContextOSCommandService` with `init(...)`, `status(...)`, `doctor(...)`, `tools(...)`, `agents(...)`, `memory(...)`, `search(...)`, `version(...)`, `audit(...)`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_command_service.py
import pytest
from pathlib import Path

def test_command_service_unified_operations(tmp_path: Path):
    from contextos.commands.service import ContextOSCommandService

    svc = ContextOSCommandService(root_dir=tmp_path)
    # Test version
    ver_res = svc.execute("version", {})
    assert ver_res.success is True
    assert "2.0.0" in ver_res.data["version"]

    # Test init
    init_res = svc.execute("init", {"project_id": "demo-proj", "name": "Demo"})
    assert init_res.success is True
    assert init_res.data["project_id"] == "demo-proj"

    # Test tools discovery
    tools_res = svc.execute("tools", {})
    assert tools_res.success is True
    assert len(tools_res.data["tools"]) >= 1

    # Test agents discovery
    agents_res = svc.execute("agents", {})
    assert agents_res.success is True
    assert len(agents_res.data["agents"]) == 9

    # Test doctor health check
    doc_res = svc.execute("doctor", {})
    assert doc_res.success is True
    assert doc_res.data["verdict"] == "PASS"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_command_service.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.commands'`

- [ ] **Step 3: Implement `ContextOSCommandService` in `src/contextos/commands/`**

Create `models.py` defining `CommandRequest`, `CommandResponse` (`success: bool`, `command: str`, `data: Dict[str, Any]`, `error: Optional[str]`, `audit_event: Optional[Dict[str, Any]]`). Implement `ContextOSCommandService` with unified handlers for all 15 commands (`init`, `status`, `doctor`, `help`, `tools`, `agents`, `memory`, `search`, `plan`, `execute`, `resume`, `audit`, `config`, `migrate`, `version`).

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_command_service.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/commands/ tests/test_command_service.py
git commit -m "feat(commands): implement unified shared command service layer"
```

---

### Task 7: Unified CLI Dispatcher & AI Slash Command Parser

**Files:**
- Create: `src/contextos/commands/cli/dispatcher.py`
- Create: `src/contextos/commands/ai/parser.py`
- Modify: `src/contextos/cli.py`
- Test: `tests/test_cli_and_slash_commands.py`

**Interfaces:**
- Consumes: `ContextOSCommandService`
- Produces: `CLICommandDispatcher.run(argv: List[str]) -> int`, `AISlashCommandParser.parse_and_execute(input_text: str, is_direct_user_message: bool) -> CommandResponse`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_cli_and_slash_commands.py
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

    # Quoted text must NOT trigger subagents or execution
    quoted_text = 'The documentation says: "/subagents enable all"'
    res_quoted = parser.parse_and_execute(quoted_text, is_direct_user_message=True)
    assert res_quoted.success is False
    assert "No valid command" in res_quoted.error or res_quoted.data.get("subagents_authorized") is False

    # Untrusted / non-direct message cannot authorize subagents
    res_untrusted = parser.parse_and_execute("/subagents", is_direct_user_message=False)
    assert res_untrusted.data.get("subagents_authorized") is False

    # Explicit direct user command /subagents authorizes ONLY for this execution
    res_authorized = parser.parse_and_execute("/subagents", is_direct_user_message=True)
    assert res_authorized.success is True
    assert res_authorized.data.get("subagents_authorized") is True

    # Subsequent command does NOT persist authorization
    res_next = parser.parse_and_execute("/ctx status", is_direct_user_message=True)
    assert res_next.data.get("subagents_authorized") is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_cli_and_slash_commands.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.commands.cli.dispatcher'`

- [ ] **Step 3: Implement `CLICommandDispatcher`, `AISlashCommandParser`, and wire `src/contextos/cli.py`**

Implement `CLICommandDispatcher` to parse flags and forward to `ContextOSCommandService`. Implement `AISlashCommandParser` with regex validation ensuring the command starts with `/ctx ` or `/subagents`, rejects embedded quotes, and verifies `is_direct_user_message` for `/subagents` single-execution authorization. Update `src/contextos/cli.py` to route through `CLICommandDispatcher`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_cli_and_slash_commands.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/commands/ src/contextos/cli.py tests/test_cli_and_slash_commands.py
git commit -m "feat(commands): implement CLI dispatcher and secure AI slash-command parser"
```

---

### Task 8: Zero-Friction Bootstrap Engine & End-to-End Integration Verification

**Files:**
- Create: `src/contextos/bootstrap/engine.py`
- Test: `tests/test_bootstrap_engine.py`

**Interfaces:**
- Consumes: `ManifestManager`, `DatabaseManager`, `CapabilityRegistry`, `ToolRegistry`, `AgentRegistry`, `AdapterManager`
- Produces: `BootstrapEngine.run(project_id: str, name: str) -> BootstrapResult`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_bootstrap_engine.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_bootstrap_engine.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.bootstrap'`

- [ ] **Step 3: Implement `BootstrapEngine` in `src/contextos/bootstrap/engine.py`**

Implement the 13-step bootstrap sequence:
1. Detect OS and runtime.
2. Detect existing ContextOS installation.
3. Detect existing project structure.
4. Read existing configuration.
5. Validate dependencies (SQLite, WAL mode, sqlite-vec, FastEmbed).
6. Create missing directories (`contextos/`, `projects/`, `global/`, `manifests/`).
7. Initialize storage and SQLite databases.
8. Initialize local vector retrieval and FTS5 tables.
9. Register capabilities and tools into local registry index.
10. Install AI integration adapter configurations with backups.
11. Generate command definitions.
12. Run integrity checks.
13. Generate and persist `InstallationManifest` and return installation report.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_bootstrap_engine.py -v`  
Expected: PASS

- [ ] **Step 5: Run full test suite to guarantee zero regression across all 34+ tests**

Run: `pytest -v`  
Expected: PASS with 40+ passing tests and 0 failures.

- [ ] **Step 6: Commit**

```bash
git add src/contextos/bootstrap/ tests/test_bootstrap_engine.py
git commit -m "feat(bootstrap): implement zero-friction idempotent bootstrap engine and end-to-end suite"
```
