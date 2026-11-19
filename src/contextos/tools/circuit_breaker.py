"""ContextOS Tool Resilience Circuit Breaker."""

import time
from typing import Optional


class CircuitBreakerOpenError(RuntimeError):
    """Raised when an operation is attempted on an OPEN circuit breaker."""
    pass


class ToolCircuitBreaker:
    """Three-state circuit breaker pattern for external and tool invocations.
    
    States:
    - CLOSED: Normal operation. Invocations permitted. Consecutive failures count towards threshold.
    - OPEN: Invocations rejected immediately. Stays open until cooldown_seconds expires.
    - HALF_OPEN: Cooldown expired. Allows a single test invocation to probe recovery.
    """

    def __init__(
        self,
        tool_id: str = "default_tool",
        failure_threshold: int = 3,
        cooldown_seconds: float = 30.0,
    ) -> None:
        self.tool_id = tool_id
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds

        self._state = "CLOSED"
        self._failure_count = 0
        self._last_failure_time: float = 0.0
        self._last_state_change: float = time.monotonic()

    @property
    def state(self) -> str:
        """Current circuit breaker state, automatically checking cooldown expiration."""
        if self._state == "OPEN":
            if (time.monotonic() - self._last_state_change) >= self.cooldown_seconds:
                self._state = "HALF_OPEN"
                self._last_state_change = time.monotonic()
        return self._state

    @property
    def failure_count(self) -> int:
        """Number of consecutive recorded failures."""
        return self._failure_count

    def check_available(self) -> None:
        """Verify that the tool is available for invocation.
        
        Raises CircuitBreakerOpenError if circuit is OPEN.
        """
        if self.state == "OPEN":
            remaining = max(0.0, self.cooldown_seconds - (time.monotonic() - self._last_state_change))
            raise CircuitBreakerOpenError(
                f"Circuit breaker for tool '{self.tool_id}' is OPEN (cooldown remaining: {remaining:.1f}s)"
            )

    def record_failure(self) -> None:
        """Record an execution failure."""
        current_state = self.state
        if current_state == "HALF_OPEN":
            # Probe failed, reopen immediately
            self._state = "OPEN"
            self._last_state_change = time.monotonic()
        else:
            self._failure_count += 1
            self._last_failure_time = time.monotonic()
            if self._failure_count >= self.failure_threshold:
                self._state = "OPEN"
                self._last_state_change = time.monotonic()

    def record_success(self) -> None:
        """Record an execution success, resetting failure counter and closing circuit."""
        self._failure_count = 0
        self._state = "CLOSED"
        self._last_state_change = time.monotonic()
