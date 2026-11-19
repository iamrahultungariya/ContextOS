# ContextOS 2.0 Phases 2 & 3: Native Orchestration & CACP Protocol Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Phase 2 (Native Orchestration) and Phase 3 (CACP Communication Protocol & Provenance) for ContextOS 2.0, establishing a centralized orchestrator, strict task state machine, dependency manager, native execution controller, deterministic canonical SHA-256 message envelope (CACP 1.0), immutable message store, and evidence trust classification.

**Architecture:** A native-first orchestration core inside `src/contextos/orchestrator/` with strict state transitions and dependency resolution, coupled with an immutable communication layer inside `src/contextos/communication/` adhering to the ContextOS Agent Communication Protocol (CACP 1.0). All tasks default to single-model native execution unless explicitly overridden by `/subagents`.

**Tech Stack:** Python 3.10+, Pydantic v2, hashlib, SQLite 3 (WAL mode), pytest.

**Spec:** ContextOS 2.0 Technical Specification (Sections 1, 2, 3, 4, 6, 7, 8, 14, 22 Phases 2 & 3).

## Global Constraints

- **Absolute Subagent Policy:** `subagents_enabled = false` by default in all orchestrator task contracts.
- **Strict State Transitions:** Rejects illegal state jumps (e.g. `PENDING` $\rightarrow$ `COMPLETED`).
- **Cryptographic Immutability:** Messages in CACP stores are append-only. Corrections must reference previous message IDs via supersession chains.
- **Deterministic Hashing:** SHA-256 calculated only over canonicalized JSON (sorted keys, compact separators).
- **Evidence Trust Rules:** Output classification must distinguish VERIFIED, SUPPORTED, UNVERIFIED, CONFLICTED, and REJECTED. Conflicting evidence must never be silently discarded.

## Review Focus

1. **Illegal State Transitions:** Attempting to transition a task directly from `PENDING` or `FAILED` to `COMPLETED` without `VALIDATING` must raise `IllegalStateTransitionError`.
2. **Cycle and Blocked Dependency Deadlocks:** Circular dependencies in execution plans must be detected during planning and immediately rejected with `DependencyCycleError`.
3. **Payload Tamper Detection:** Any alteration to a CACP message's payload after generation must be flagged as corrupted by `IntegrityVerifier`.
4. **Message Supersession Preservation:** Correcting a previous message must retain the original unchanged in the message store while advancing the accepted-result pointer.
5. **Conflicting Evidence Preservation:** When two sources provide contradictory facts, trust status must resolve to `CONFLICTED` rather than silently picking one.

---

### Task 1: Task Contract & Strict State Machine

**Files:**
- Create: `src/contextos/orchestrator/models.py`
- Create: `src/contextos/orchestrator/task.py`
- Test: `tests/test_task_state_machine.py`

**Interfaces:**
- Consumes: `pydantic`
- Produces: `TaskContract`, `TaskStatus` enum, `ExecutionAuthority`, `IllegalStateTransitionError`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_task_state_machine.py
import pytest

def test_task_contract_valid_lifecycle():
    from contextos.orchestrator.task import TaskStateController, IllegalStateTransitionError
    from contextos.orchestrator.models import TaskContract, TaskStatus

    task = TaskContract(
        task_id="t1",
        execution_id="e1",
        objective="Build parser"
    )
    ctrl = TaskStateController(task)
    assert task.status == TaskStatus.PENDING

    ctrl.transition(TaskStatus.PLANNED)
    ctrl.transition(TaskStatus.READY)
    ctrl.transition(TaskStatus.RUNNING)
    ctrl.transition(TaskStatus.VALIDATING)
    ctrl.transition(TaskStatus.COMPLETED)
    assert task.status == TaskStatus.COMPLETED

def test_task_contract_illegal_transition_rejected():
    from contextos.orchestrator.task import TaskStateController, IllegalStateTransitionError
    from contextos.orchestrator.models import TaskContract, TaskStatus

    task = TaskContract(task_id="t2", execution_id="e1", objective="Test")
    ctrl = TaskStateController(task)
    # Direct jump from PENDING to COMPLETED is forbidden
    with pytest.raises(IllegalStateTransitionError):
        ctrl.transition(TaskStatus.COMPLETED)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_task_state_machine.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.orchestrator'`

- [ ] **Step 3: Implement `TaskContract` and `TaskStateController` in `src/contextos/orchestrator/`**

Create `models.py` with `TaskStatus` (`PENDING`, `PLANNED`, `READY`, `RUNNING`, `BLOCKED`, `FAILED`, `VALIDATING`, `REJECTED`, `COMPLETED`, `CANCELLED`, `INTERRUPTED`), `ExecutionAuthority` (`native_execution=True`, `subagents_authorized=False`), and `TaskContract`. Implement state machine transition graph in `task.py`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_task_state_machine.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/orchestrator/ tests/test_task_state_machine.py
git commit -m "feat(orchestrator): implement task contract and strict state machine"
```

---

### Task 2: Dependency Manager & Cycle Detection

**Files:**
- Create: `src/contextos/orchestrator/dependency.py`
- Test: `tests/test_dependency_manager.py`

**Interfaces:**
- Consumes: `TaskContract`, `TaskStatus`
- Produces: `DependencyManager` with `add_task(task: TaskContract)`, `get_executable_tasks() -> List[TaskContract]`, `validate_dependencies() -> None`, `has_cycles() -> bool`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_dependency_manager.py
import pytest

def test_dependency_resolution_and_cycle_detection():
    from contextos.orchestrator.dependency import DependencyManager, DependencyCycleError
    from contextos.orchestrator.models import TaskContract, TaskStatus

    mgr = DependencyManager()
    t1 = TaskContract(task_id="t1", execution_id="e1", objective="Task 1", dependencies=[])
    t2 = TaskContract(task_id="t2", execution_id="e1", objective="Task 2", dependencies=["t1"])
    mgr.add_tasks([t1, t2])
    mgr.validate()

    ready = mgr.get_ready_tasks()
    assert len(ready) == 1
    assert ready[0].task_id == "t1"

    # Cycle detection
    cycle_mgr = DependencyManager()
    ca = TaskContract(task_id="ca", execution_id="e1", objective="A", dependencies=["cb"])
    cb = TaskContract(task_id="cb", execution_id="e1", objective="B", dependencies=["ca"])
    cycle_mgr.add_tasks([ca, cb])
    with pytest.raises(DependencyCycleError):
        cycle_mgr.validate()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_dependency_manager.py -v`  
Expected: FAIL with `ModuleNotFoundError` or `ImportError`

- [ ] **Step 3: Implement `DependencyManager` in `src/contextos/orchestrator/dependency.py`**

Implement topological sort via Kahn's algorithm or DFS, tracking in-degrees and completed prerequisites. Raise `DependencyCycleError` when a cycle is present.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_dependency_manager.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/orchestrator/dependency.py tests/test_dependency_manager.py
git commit -m "feat(orchestrator): implement dependency manager and cycle detection"
```

---

### Task 3: Execution Planner & Mode Intelligence

**Files:**
- Create: `src/contextos/orchestrator/planner.py`
- Test: `tests/test_execution_planner.py`

**Interfaces:**
- Consumes: `TaskContract`, `CapabilityRegistry`
- Produces: `ExecutionPlanner` with `plan(request: str, mode: Optional[str] = None) -> List[TaskContract]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_execution_planner.py
import pytest

def test_execution_planner_modes():
    from contextos.orchestrator.planner import ExecutionPlanner
    from contextos.orchestrator.models import TaskStatus

    planner = ExecutionPlanner()
    
    # Quick mode
    quick_plan = planner.plan(request="Fix typo in heading", mode="quick")
    assert len(quick_plan) == 1
    assert quick_plan[0].execution_authority.native_execution is True
    assert quick_plan[0].execution_authority.subagents_authorized is False

    # Deep mode
    deep_plan = planner.plan(request="Implement user authentication with JWT", mode="deep")
    assert len(deep_plan) >= 2
    assert all(t.execution_authority.subagents_authorized is False for t in deep_plan)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_execution_planner.py -v`  
Expected: FAIL with `ModuleNotFoundError` or `ImportError`

- [ ] **Step 3: Implement `ExecutionPlanner` in `src/contextos/orchestrator/planner.py`**

Implements intent classification and structured stage breakdown for Quick (single direct task), Deep (staged plan with dependencies and validation rules), and Long (multi-stage with persistent checkpoints). Guarantees `subagents_authorized = False`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_execution_planner.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/orchestrator/planner.py tests/test_execution_planner.py
git commit -m "feat(orchestrator): implement execution planner and mode intelligence"
```

---

### Task 4: Native Execution Controller & Intermediate Validator

**Files:**
- Create: `src/contextos/orchestrator/native_controller.py`
- Test: `tests/test_native_controller.py`

**Interfaces:**
- Consumes: `TaskContract`, `TaskStateController`
- Produces: `NativeExecutionController` with `execute_task(task: TaskContract, action_fn: Callable) -> Dict[str, Any]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_native_controller.py
import pytest

def test_native_controller_executes_and_validates():
    from contextos.orchestrator.native_controller import NativeExecutionController
    from contextos.orchestrator.models import TaskContract, TaskStatus

    controller = NativeExecutionController()
    task = TaskContract(
        task_id="t-val",
        execution_id="e-val",
        objective="Compute sum",
        validation_rules=[{"rule": "positive_result"}]
    )

    def success_action(inputs):
        return {"value": 42}

    res = controller.execute_task(task, action_fn=success_action)
    assert res["success"] is True
    assert task.status == TaskStatus.COMPLETED

    # Failing validation
    failing_task = TaskContract(
        task_id="t-fail",
        execution_id="e-val",
        objective="Compute sum",
        validation_rules=[{"rule": "must_be_positive"}]
    )
    def fail_action(inputs):
        return {"value": -5}

    res_fail = controller.execute_task(failing_task, action_fn=fail_action)
    assert res_fail["success"] is False
    assert failing_task.status in (TaskStatus.REJECTED, TaskStatus.FAILED)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_native_controller.py -v`  
Expected: FAIL

- [ ] **Step 3: Implement `NativeExecutionController` in `src/contextos/orchestrator/native_controller.py`**

Drives task execution through `READY` $\rightarrow$ `RUNNING` $\rightarrow$ `action_fn` $\rightarrow$ `VALIDATING` $\rightarrow$ `COMPLETED` (or `REJECTED`/`FAILED`). Verifies validation rules against result dictionaries.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_native_controller.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/orchestrator/native_controller.py tests/test_native_controller.py
git commit -m "feat(orchestrator): implement native execution controller and validation gate"
```

---

### Task 5: Central Orchestrator Coordination Engine

**Files:**
- Create: `src/contextos/orchestrator/orchestrator.py`
- Create: `src/contextos/orchestrator/__init__.py`
- Test: `tests/test_central_orchestrator.py`

**Interfaces:**
- Consumes: `ExecutionPlanner`, `DependencyManager`, `NativeExecutionController`
- Produces: `CentralOrchestrator` with `coordinate(request: str, mode: Optional[str] = None) -> Dict[str, Any]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_central_orchestrator.py
import pytest

def test_central_orchestrator_end_to_end_native_flow():
    from contextos.orchestrator.orchestrator import CentralOrchestrator
    from contextos.orchestrator.models import TaskStatus

    orch = CentralOrchestrator()
    result = orch.coordinate(request="Analyze system logs", mode="deep")
    assert result["success"] is True
    assert result["execution_authority"]["native_execution"] is True
    assert result["execution_authority"]["subagents_authorized"] is False
    assert len(result["completed_tasks"]) >= 1
    assert all(t.status == TaskStatus.COMPLETED for t in result["completed_tasks"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_central_orchestrator.py -v`  
Expected: FAIL

- [ ] **Step 3: Implement `CentralOrchestrator` in `src/contextos/orchestrator/orchestrator.py`**

Coordinates request $\rightarrow$ capability check $\rightarrow$ plan generation $\rightarrow$ dependency graph verification $\rightarrow$ native execution loop $\rightarrow$ result aggregation.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_central_orchestrator.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/orchestrator/ tests/test_central_orchestrator.py
git commit -m "feat(orchestrator): implement central orchestrator engine"
```

---

### Task 6: CACP 1.0 Message Envelope & Canonical Hashing

**Files:**
- Create: `src/contextos/communication/protocol.py`
- Create: `src/contextos/communication/integrity.py`
- Test: `tests/test_cacp_protocol.py`

**Interfaces:**
- Consumes: `pydantic`, `hashlib`, `json`
- Produces: `CACPMessage`, `IntegrityVerifier` with `compute_canonical_hash(payload: Dict) -> str`, `verify_message(msg: CACPMessage) -> bool`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_cacp_protocol.py
import pytest

def test_cacp_message_envelope_and_canonical_integrity():
    from contextos.communication.protocol import CACPMessage
    from contextos.communication.integrity import IntegrityVerifier

    msg = CACPMessage(
        sender="researcher",
        receiver="architect",
        task_id="t-1",
        execution_id="e-1",
        message_type="task_result",
        payload={"status": "completed", "findings": ["Evidence A", "Evidence B"]}
    )
    assert msg.protocol == "CACP"
    assert msg.protocol_version == "1.0"
    assert msg.integrity["algorithm"] == "SHA-256"
    assert msg.integrity["payload_hash"] is not None

    # Integrity check
    verifier = IntegrityVerifier()
    assert verifier.verify_message(msg) is True

    # Tampering with payload must fail verification
    msg.payload["status"] = "tampered"
    assert verifier.verify_message(msg) is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_cacp_protocol.py -v`  
Expected: FAIL with `ModuleNotFoundError: No module named 'contextos.communication'`

- [ ] **Step 3: Implement `CACPMessage` and `IntegrityVerifier` in `src/contextos/communication/`**

Create `protocol.py` with standard CACP 1.0 envelope. Create `integrity.py` with deterministic JSON canonicalization (`sort_keys=True`, `separators=(',', ':')`) and SHA-256 hashing.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_cacp_protocol.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/communication/protocol.py src/contextos/communication/integrity.py tests/test_cacp_protocol.py
git commit -m "feat(communication): implement CACP message envelope and canonical integrity verifier"
```

---

### Task 7: Immutable Message Store & Supersession Lineage

**Files:**
- Create: `src/contextos/communication/store.py`
- Test: `tests/test_message_store.py`

**Interfaces:**
- Consumes: `CACPMessage`, `IntegrityVerifier`
- Produces: `ImmutableMessageStore` with `append_message(msg: CACPMessage)`, `get_message(msg_id: str) -> Optional[CACPMessage]`, `get_task_messages(task_id: str) -> List[CACPMessage]`, `get_active_result(task_id: str) -> Optional[CACPMessage]`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_message_store.py
import pytest
from pathlib import Path

def test_immutable_message_store_and_supersession(tmp_path: Path):
    from contextos.communication.protocol import CACPMessage
    from contextos.communication.store import ImmutableMessageStore

    store = ImmutableMessageStore(storage_dir=tmp_path)
    
    # First message
    m1 = CACPMessage(
        sender="developer", receiver="tester",
        task_id="t1", execution_id="e1",
        message_type="task_result",
        payload={"result": "version 1"}
    )
    store.append_message(m1)
    assert store.get_active_result("t1").message_id == m1.message_id

    # Corrected message with supersession
    m2 = CACPMessage(
        sender="developer", receiver="tester",
        task_id="t1", execution_id="e1",
        message_type="task_result",
        payload={"result": "version 2 (corrected)"},
        supersedes_message_id=m1.message_id,
        correction_reason="Fixed off-by-one error"
    )
    store.append_message(m2)

    # Active result is m2, but m1 is still safely preserved in history!
    assert store.get_active_result("t1").message_id == m2.message_id
    history = store.get_task_messages("t1")
    assert len(history) == 2
    assert history[0].message_id == m1.message_id
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_message_store.py -v`  
Expected: FAIL

- [ ] **Step 3: Implement `ImmutableMessageStore` in `src/contextos/communication/store.py`**

Append-only message log per task and execution. Rejects duplicate message IDs. Tracks active result pointer without mutating historical messages.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_message_store.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/communication/store.py tests/test_message_store.py
git commit -m "feat(communication): implement immutable message store and supersession lineage"
```

---

### Task 8: Acknowledgement Handler, Retry & Idempotency Engine

**Files:**
- Create: `src/contextos/communication/ack.py`
- Create: `src/contextos/communication/retry.py`
- Test: `tests/test_ack_and_retry.py`

**Interfaces:**
- Consumes: `CACPMessage`
- Produces: `AckState` enum, `AcknowledgementHandler`, `RetryManager` with `should_retry(attempts: int) -> bool`, `is_duplicate(idempotency_key: str) -> bool`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_ack_and_retry.py
import pytest

def test_ack_handler_and_idempotency():
    from contextos.communication.ack import AcknowledgementHandler, AckState
    from contextos.communication.retry import RetryManager
    from contextos.communication.protocol import CACPMessage

    ack_mgr = AcknowledgementHandler()
    ack = ack_mgr.create_ack(message_id="m123", state=AckState.VALIDATED)
    assert ack["original_message_id"] == "m123"
    assert ack["state"] == AckState.VALIDATED

    retry_mgr = RetryManager(max_retries=3)
    assert retry_mgr.is_duplicate("key_1") is False
    retry_mgr.record_operation("key_1")
    assert retry_mgr.is_duplicate("key_1") is True
    assert retry_mgr.should_retry(attempts=1) is True
    assert retry_mgr.should_retry(attempts=3) is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_ack_and_retry.py -v`  
Expected: FAIL

- [ ] **Step 3: Implement `AcknowledgementHandler` and `RetryManager` in `src/contextos/communication/`**

Create `ack.py` with `AckState` (`RECEIVED`, `VALIDATED`, `REJECTED`, `PROCESSING`, `COMPLETED`). Create `retry.py` with bounded retries, exponential backoff with jitter calculation, and in-memory idempotency cache.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_ack_and_retry.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/communication/ack.py src/contextos/communication/retry.py tests/test_ack_and_retry.py
git commit -m "feat(communication): implement ack handler, bounded retry, and idempotency engine"
```

---

### Task 9: Evidence Trust Classifier & Conflict Resolver

**Files:**
- Create: `src/contextos/communication/provenance.py`
- Test: `tests/test_provenance_classifier.py`

**Interfaces:**
- Consumes: `pydantic`
- Produces: `EvidenceTrustClassifier`, `TrustStatus` enum (`VERIFIED`, `SUPPORTED`, `UNVERIFIED`, `CONFLICTED`, `REJECTED`)

- [ ] **Step 1: Write the failing test**

```python
# tests/test_provenance_classifier.py
import pytest

def test_evidence_trust_and_conflict_classification():
    from contextos.communication.provenance import EvidenceTrustClassifier, TrustStatus

    classifier = EvidenceTrustClassifier()

    # Fact with independent verification proof
    status_verified = classifier.classify(source_ids=["src_1"], verified_externally=True)
    assert status_verified == TrustStatus.VERIFIED

    # Conflicting statements
    conflict_status = classifier.resolve_conflict(
        fact_a="Max connection pool size is 20",
        fact_b="Max connection pool size is 50"
    )
    assert conflict_status == TrustStatus.CONFLICTED
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_provenance_classifier.py -v`  
Expected: FAIL

- [ ] **Step 3: Implement `EvidenceTrustClassifier` in `src/contextos/communication/provenance.py`**

Classifies trust statuses and flags contradicting assertions as `CONFLICTED` without silently dropping conflicting evidence.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_provenance_classifier.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/contextos/communication/provenance.py tests/test_provenance_classifier.py
git commit -m "feat(communication): implement evidence trust classifier and conflict resolver"
```

---

### Task 10: End-to-End Orchestrator + CACP Integration & Command Service Wiring

**Files:**
- Modify: `src/contextos/commands/service.py`
- Modify: `src/contextos/orchestrator/__init__.py`
- Modify: `src/contextos/communication/__init__.py`
- Test: `tests/test_orchestrator_integration.py`

**Interfaces:**
- Consumes: `CentralOrchestrator`, `ImmutableMessageStore`, `CACPMessage`
- Produces: Integrated `plan` and `execute` pipelines in `ContextOSCommandService`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_orchestrator_integration.py
import pytest
from pathlib import Path

def test_command_service_orchestration_integration(tmp_path: Path):
    from contextos.commands.service import ContextOSCommandService

    svc = ContextOSCommandService(root_dir=tmp_path)
    # Plan via orchestrator
    plan_res = svc.execute("plan", {"request": "Setup database caching", "mode": "deep"})
    assert plan_res.success is True
    assert "tasks" in plan_res.data
    assert len(plan_res.data["tasks"]) >= 2

    # Execute via native orchestrator
    exec_res = svc.execute("execute", {"request": "Setup database caching", "mode": "deep"})
    assert exec_res.success is True
    assert exec_res.data["execution_authority"]["native_execution"] is True
    assert exec_res.data["execution_authority"]["subagents_authorized"] is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_orchestrator_integration.py -v`  
Expected: FAIL

- [ ] **Step 3: Wire `CentralOrchestrator` into `ContextOSCommandService`**

Wire `_cmd_plan` and `_cmd_execute` to call `CentralOrchestrator`, populating execution plans and executing tasks with full audit logging and CACP message envelope recording.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_orchestrator_integration.py -v`  
Expected: PASS

- [ ] **Step 5: Run full test suite across all Phase 1, Phase 2, and Phase 3 suites**

Run: `pytest -v`  
Expected: PASS with 60+ passing tests and 0 failures.

- [ ] **Step 6: Commit**

```bash
git add src/contextos/ tests/test_orchestrator_integration.py
git commit -m "feat(orchestrator): wire central orchestrator and CACP protocol into command service"
```
