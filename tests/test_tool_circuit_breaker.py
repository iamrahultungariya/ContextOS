"""Unit tests for ContextOS Tool Circuit Breaker."""

import time
import pytest


def test_tool_circuit_breaker_lifecycle():
    from contextos.tools.circuit_breaker import CircuitBreakerOpenError, ToolCircuitBreaker

    cb = ToolCircuitBreaker(failure_threshold=3, cooldown_seconds=0.1)
    assert cb.state == "CLOSED"

    cb.record_failure()
    cb.record_failure()
    assert cb.state == "CLOSED"
    cb.record_failure()
    assert cb.state == "OPEN"

    with pytest.raises(CircuitBreakerOpenError, match="Circuit breaker for tool .* is OPEN"):
        cb.check_available()

    # Wait for cooldown
    time.sleep(0.15)
    assert cb.state == "HALF_OPEN"
    # Should not raise in HALF_OPEN (allows probe)
    cb.check_available()

    # Recovery on success
    cb.record_success()
    assert cb.state == "CLOSED"
    assert cb.failure_count == 0


def test_tool_circuit_breaker_half_open_failure_reopens():
    from contextos.tools.circuit_breaker import CircuitBreakerOpenError, ToolCircuitBreaker

    cb = ToolCircuitBreaker(failure_threshold=2, cooldown_seconds=0.05)
    cb.record_failure()
    cb.record_failure()
    assert cb.state == "OPEN"

    time.sleep(0.07)
    assert cb.state == "HALF_OPEN"

    # Failing probe in HALF_OPEN reopens circuit
    cb.record_failure()
    assert cb.state == "OPEN"

    with pytest.raises(CircuitBreakerOpenError):
        cb.check_available()
