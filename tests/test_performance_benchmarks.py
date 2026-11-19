"""Performance benchmark suite verifying ContextOS 2.0 latency floors."""

import time
import pytest
from contextos.capabilities.registry import CapabilityRegistry
from contextos.tools.registry import ToolRegistry
from contextos.agents.registry import AgentRegistry
from contextos.communication.protocol import CACPMessage
from contextos.communication.integrity import IntegrityVerifier


def test_registry_lookup_latencies():
    # 1. Capability registry lookup benchmark
    cap_registry = CapabilityRegistry()
    cap_registry.load_defaults()

    t0 = time.perf_counter()
    for _ in range(100):
        cap = cap_registry.get("orchestration.native")
        assert cap is not None
    cap_elapsed_ms = (time.perf_counter() - t0) * 10  # average ms per lookup * 1000 / 100
    assert cap_elapsed_ms < 10.0, f"Capability lookup took {cap_elapsed_ms:.3f}ms, expected < 10ms"

    # 2. Tool registry lookup benchmark
    tool_registry = ToolRegistry()
    tool_registry.load_defaults()

    t0 = time.perf_counter()
    for _ in range(100):
        tool = tool_registry.get("memory.search")
        assert tool is not None
    tool_elapsed_ms = (time.perf_counter() - t0) * 10
    assert tool_elapsed_ms < 10.0, f"Tool lookup took {tool_elapsed_ms:.3f}ms, expected < 10ms"

    # 3. Agent registry lookup benchmark
    agent_registry = AgentRegistry()
    agent_registry.load_defaults()

    t0 = time.perf_counter()
    for _ in range(100):
        agent = agent_registry.get("researcher")
        assert agent is not None
    agent_elapsed_ms = (time.perf_counter() - t0) * 10
    assert agent_elapsed_ms < 10.0, f"Agent lookup took {agent_elapsed_ms:.3f}ms, expected < 10ms"


def test_cacp_message_canonical_hashing_latency():
    msg = CACPMessage(
        task_id="bench-task-1",
        execution_id="bench-exec-1",
        sender="planner",
        receiver="developer",
        message_type="task_assignment",
        payload={"task_id": "bench-1", "objective": "Benchmark payload serialization speed", "items": list(range(50))},
    )

    t0 = time.perf_counter()
    for _ in range(100):
        _ = IntegrityVerifier.compute_payload_hash(msg.payload)
    hash_elapsed_ms = (time.perf_counter() - t0) * 10
    assert hash_elapsed_ms < 5.0, f"CACP canonical hash took {hash_elapsed_ms:.3f}ms, expected < 5ms"
