# ContextOS 2.0 Phases 4–7: Explicit Subagents, Durable Recovery, Security & Release Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete ContextOS 2.0 by delivering Phase 4 (Explicit Subagent Controller), Phase 5 (Durable Checkpoints & Safe Recovery Engine), Phase 6 (Security Permission Gate & Tool Circuit Breakers), and Phase 7 (End-to-End Integration, Benchmarking, and Release Documentation).

**Architecture:** Completes the 6-layer ContextOS 2.0 architecture: Layer 3 Orchestration (Native + Explicit Subagent Controllers), Layer 4 CACP Communication, Layer 5 Execution & Security Permissions, and Layer 6 Memory & Durable Checkpoints.

**Tech Stack:** Python 3.10+, Pydantic v2, SQLite 3 (WAL mode), `sqlite-vec`, `fastembed`, pytest.

**Spec:** ContextOS 2.0 Technical Specification (Sections 2, 4.3, 15, 16, 17, 18, 22, 23, 24).

## Global Constraints

- **Absolute Subagent Gate:** Subagent execution requires explicit `/subagents` user authorization. Complex or long tasks must NEVER auto-activate subagents.
- **Fail-Closed Permissions:** Permission engine rejects unauthorized operations.
- **Safe Recovery:** Resumption from checkpoints must reconcile side-effects and never repeat unsafe operations.
- **Backward Compatibility:** All existing test suites (67 tests) must continue passing.

## Review Focus

1. **Subagent Environmental Capability:** If subagents are requested in an unsupported environment, raise a clear capability error rather than silently failing or pretending dispatch occurred.
2. **Checkpoint Tampering Rejection:** Corrupted or modified checkpoints must fail hash validation and revert to the previous valid checkpoint.
3. **Permission Denial Integrity:** Attempting a write operation with a read-only specialist manifest (e.g. researcher) must fail closed with a `PermissionDeniedError`.
4. **Idempotent Resumption:** Resuming an interrupted staged task must skip already completed stages without repeating writes.
5. **Performance Floor:** In-memory capability and tool lookups must execute in under 10ms.

---

### Task 1: Explicit Subagent Controller & Scoped Authorization Gate

**Files:**
- Create: `src/contextos/orchestrator/subagent_controller.py`
- Test: `tests/test_subagent_controller.py`

**Interfaces:**
- Consumes: `AgentRegistry`, `TaskContract`, `CACPMessage`, `AISlashCommandParser`
- Produces: `ExplicitSubagentController` with `dispatch(task: TaskContract, subagents_authorized: bool) -> Dict[str, Any]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_subagent_controller.py
import pytest

def test_subagent_controller_authorization_gate():
    from contextos.orchestrator.subagent_controller import ExplicitSubagentController, SubagentAuthorizationError
    from contextos.orchestrator.models import TaskContract

    controller = ExplicitSubagentController()
    task = TaskContract(task_id="t-sub", execution_id="e-sub", objective="Heavy research")

    # Unauthorized dispatch must raise error
    with pytest.raises(SubagentAuthorizationError, match="explicit /subagents command"):
        controller.dispatch(task, subagents_authorized=False)

    # Authorized dispatch proceeds cleanly with specialist manifest
    res = controller.dispatch(task, subagents_authorized=True, specialist_id="researcher")
    assert res["success"] is True
    assert res["specialist_id"] == "researcher"
    assert res["assigned_permissions"]["filesystem_write"] is False  # Least privilege enforced
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_subagent_controller.py -v`  
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `ExplicitSubagentController` in `src/contextos/orchestrator/subagent_controller.py`**

Implements strict authorization checking, specialist selection from `AgentRegistry`, permission scoping, and isolated task execution.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_subagent_controller.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/orchestrator/subagent_controller.py tests/test_subagent_controller.py
git commit -m "feat(orchestrator): implement explicit subagent controller and authorization gate"
```

---

### Task 2: Durable Checkpoint Engine with Cryptographic Verification

**Files:**
- Create: `src/contextos/execution/durable_checkpoint.py`
- Test: `tests/test_durable_checkpoint.py`

**Interfaces:**
- Consumes: `pydantic`, `hashlib`, `json`
- Produces: `DurableCheckpoint`, `DurableCheckpointManager` with `save_checkpoint(cp: DurableCheckpoint) -> Path`, `load_checkpoint(cp_id: str) -> Optional[DurableCheckpoint]`, `verify_integrity(cp: DurableCheckpoint) -> bool`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_durable_checkpoint.py
import pytest
from pathlib import Path

def test_durable_checkpoint_integrity_and_persistence(tmp_path: Path):
    from contextos.execution.durable_checkpoint import DurableCheckpointManager, DurableCheckpoint

    mgr = DurableCheckpointManager(storage_dir=tmp_path)
    cp = DurableCheckpoint(
        checkpoint_id="cp-001",
        execution_id="exec-001",
        task_id="task-001",
        completed_stages=["stage_1", "stage_2"],
        pending_stages=["stage_3"],
        validated_outputs={"stage_1": {"ok": True}},
        next_action="run_stage_3"
    )
    saved_path = mgr.save_checkpoint(cp)
    assert saved_path.exists()
    assert cp.integrity_hash is not None

    loaded = mgr.load_checkpoint("cp-001")
    assert loaded is not None
    assert mgr.verify_integrity(loaded) is True

    # Tampered checkpoint must fail verification
    loaded.completed_stages.append("unvalidated_stage")
    assert mgr.verify_integrity(loaded) is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_durable_checkpoint.py -v`  
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `DurableCheckpoint` and `DurableCheckpointManager` in `src/contextos/execution/durable_checkpoint.py`**

Implements canonical JSON hashing via SHA-256 and atomic filesystem/JSON writes.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_durable_checkpoint.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/execution/durable_checkpoint.py tests/test_durable_checkpoint.py
git commit -m "feat(execution): implement durable checkpoint engine with cryptographic verification"
```

---

### Task 3: Safe Checkpoint Recovery Engine & Side-Effect Reconciliation

**Files:**
- Create: `src/contextos/execution/recovery_controller.py`
- Test: `tests/test_recovery_controller.py`

**Interfaces:**
- Consumes: `DurableCheckpointManager`, `DurableCheckpoint`
- Produces: `RecoveryController` with `detect_interruption(execution_id: str) -> bool`, `recover(execution_id: str) -> Dict[str, Any]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_recovery_controller.py
import pytest
from pathlib import Path

def test_recovery_controller_safely_resumes(tmp_path: Path):
    from contextos.execution.durable_checkpoint import DurableCheckpointManager, DurableCheckpoint
    from contextos.execution.recovery_controller import RecoveryController

    cp_mgr = DurableCheckpointManager(storage_dir=tmp_path)
    cp = DurableCheckpoint(
        checkpoint_id="cp-rec-1",
        execution_id="exec-rec",
        task_id="task-rec",
        completed_stages=["extract_archive"],
        pending_stages=["process_data", "generate_report"],
        validated_outputs={"extract_archive": {"files": 5}},
        next_action="process_data"
    )
    cp_mgr.save_checkpoint(cp)

    rec_ctrl = RecoveryController(checkpoint_manager=cp_mgr)
    assert rec_ctrl.detect_interruption("exec-rec") is True

    recovery_state = rec_ctrl.recover("exec-rec")
    assert recovery_state["success"] is True
    assert recovery_state["resume_from_stage"] == "process_data"
    assert "extract_archive" in recovery_state["already_completed"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_recovery_controller.py -v`  
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `RecoveryController` in `src/contextos/execution/recovery_controller.py`**

Reconstructs execution state from latest verified checkpoint, reconciles completed stages, and determines earliest safe continuation point.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_recovery_controller.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/execution/recovery_controller.py tests/test_recovery_controller.py
git commit -m "feat(execution): implement safe recovery controller and side-effect reconciliation"
```

---

### Task 4: Security Permission Engine & Tool Access Gate

**Files:**
- Create: `src/contextos/security/permissions.py`
- Test: `tests/test_security_permissions.py`

**Interfaces:**
- Consumes: `AgentManifest`, `ToolDeclaration`
- Produces: `PermissionEngine`, `PermissionDeniedError` with `check_permission(agent: AgentManifest, required_permission: str) -> bool`, `enforce_tool_access(agent: AgentManifest, tool: ToolDeclaration)`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_security_permissions.py
import pytest

def test_permission_engine_enforcement():
    from contextos.security.permissions import PermissionEngine, PermissionDeniedError
    from contextos.agents.models import AgentManifest
    from contextos.tools.models import ToolDeclaration, SideEffectType

    engine = PermissionEngine()
    read_only_agent = AgentManifest(
        agent_id="researcher",
        display_name="Researcher",
        role="research",
        description="Read only",
        permissions={"memory_read": True, "filesystem_write": False}
    )
    write_tool = ToolDeclaration(
        tool_id="fs.write",
        name="Write file",
        description="write to disk",
        category="system",
        input_schema="in.v1",
        output_schema="out.v1",
        side_effect=SideEffectType.NON_IDEMPOTENT_WRITE,
        permissions={"filesystem_write": True}
    )

    with pytest.raises(PermissionDeniedError, match="lacks permission 'filesystem_write'"):
        engine.enforce_tool_access(agent=read_only_agent, tool=write_tool)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_security_permissions.py -v`  
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `PermissionEngine` in `src/contextos/security/permissions.py`**

Fails closed. Enforces `memory_read`, `memory_write`, `filesystem_write`, `external_network`, and `subagents_dispatch`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_security_permissions.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/security/ tests/test_security_permissions.py
git commit -m "feat(security): implement security permission engine and tool access gate"
```

---

### Task 5: Tool Resilience Circuit Breaker & Performance Verification

**Files:**
- Create: `src/contextos/tools/circuit_breaker.py`
- Test: `tests/test_tool_circuit_breaker.py`
- Test: `tests/test_performance_benchmarks.py`

**Interfaces:**
- Consumes: `ToolDeclaration`
- Produces: `ToolCircuitBreaker` (`CLOSED`, `OPEN`, `HALF_OPEN`), latency tests for registries

- [ ] **Step 1: Write the failing test**

```python
# tests/test_tool_circuit_breaker.py
import pytest

def test_tool_circuit_breaker_lifecycle():
    from contextos.tools.circuit_breaker import ToolCircuitBreaker, CircuitBreakerOpenError

    cb = ToolCircuitBreaker(failure_threshold=3, cooldown_seconds=0.1)
    assert cb.state == "CLOSED"

    cb.record_failure()
    cb.record_failure()
    assert cb.state == "CLOSED"
    cb.record_failure()
    assert cb.state == "OPEN"

    with pytest.raises(CircuitBreakerOpenError):
        cb.check_available()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_tool_circuit_breaker.py -v`  
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `ToolCircuitBreaker` in `src/contextos/tools/circuit_breaker.py` and benchmark test**

Implements standard state machine for circuit breaking: `CLOSED` $\rightarrow$ `OPEN` on consecutive failures, `HALF_OPEN` probe on cooldown expiration, reset on success. Implements benchmark test asserting registry lookup is $<10\text{ ms}$.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_tool_circuit_breaker.py tests/test_performance_benchmarks.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/tools/circuit_breaker.py tests/test_tool_circuit_breaker.py tests/test_performance_benchmarks.py
git commit -m "feat(tools): implement tool circuit breaker and performance benchmark suite"
```

---

### Task 6: Full Integration & Command Service Wiring

**Files:**
- Modify: `src/contextos/commands/service.py`
- Modify: `src/contextos/orchestrator/orchestrator.py`
- Test: `tests/test_contextos2_e2e.py`

**Interfaces:**
- Consumes: `ExplicitSubagentController`, `DurableCheckpointManager`, `RecoveryController`, `PermissionEngine`
- Produces: Fully integrated `resume`, `subagents`, and end-to-end execution

- [ ] **Step 1: Write the failing test**

```python
# tests/test_contextos2_e2e.py
import pytest
from pathlib import Path

def test_contextos2_end_to_end_subsystem_integration(tmp_path: Path):
    from contextos.commands.service import ContextOSCommandService

    svc = ContextOSCommandService(root_dir=tmp_path)
    
    # 1. Status query
    status = svc.execute("status", {})
    assert status.success is True
    assert status.data["version"] == "2.0.0"

    # 2. Execution with durable checkpoint creation
    exec_res = svc.execute("execute", {"request": "Initialize and verify cache pipeline", "mode": "long"})
    assert exec_res.success is True
    assert "cacp_message_id" in exec_res.data

    # 3. Resume interrupted task
    resume_res = svc.execute("resume", {"execution_id": "test-interrupted", "project_id": "default-project"})
    assert "success" in resume_res.data or resume_res.success is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_contextos2_e2e.py -v`  
Expected: FAIL

- [ ] **Step 3: Update `service.py` and `orchestrator.py` with durable recovery and permission wiring**

Wire `DurableCheckpointManager` and `RecoveryController` into `service._cmd_resume` and `orchestrator.coordinate`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_contextos2_e2e.py -v`  
Expected: PASS

- [ ] **Step 5: Run full test suite across all Phase 1–7 tests**

Run: `pytest -v`  
Expected: PASS with 75+ passing tests and 0 failures.

- [ ] **Step 6: Commit**

```bash
git add src/contextos/ tests/test_contextos2_e2e.py
git commit -m "feat(orchestrator): finalize end-to-end ContextOS 2.0 subsystem integration"
```

---

### Task 7: Documentation & Release Manifest Finalization

**Files:**
- Modify: `README.md`
- Modify: `src/contextos/manifest.py`

**Interfaces:**
- Updates user guide, architectural docs, CACP specification, and release manifest to ContextOS 2.0.

- [ ] **Step 1: Update README.md with ContextOS 2.0 Architecture & Features**
- [ ] **Step 2: Run complete test suite**
- [ ] **Step 3: Commit**

```bash
git add README.md src/contextos/manifest.py
git commit -m "docs(release): update README and release manifest for ContextOS 2.0"
```
