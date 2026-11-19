"""ContextOS Retry Policy, Backoff, and Idempotency Engine."""

from __future__ import annotations

import random
from typing import Set


class RetryManager:
    def __init__(self, max_retries: int = 3, base_delay_ms: int = 100, backoff_factor: float = 2.0):
        self.max_retries = max_retries
        self.base_delay_ms = base_delay_ms
        self.backoff_factor = backoff_factor
        self._seen_keys: Set[str] = set()

    def is_duplicate(self, idempotency_key: str) -> bool:
        return idempotency_key in self._seen_keys

    def record_operation(self, idempotency_key: str) -> None:
        self._seen_keys.add(idempotency_key)

    def should_retry(self, attempts: int) -> bool:
        return attempts < self.max_retries

    def compute_backoff_ms(self, attempt: int) -> int:
        """Exponential backoff with jitter."""
        multiplier = self.backoff_factor ** max(0, attempt - 1)
        delay = self.base_delay_ms * multiplier
        jitter = random.uniform(0.8, 1.2)
        return int(delay * jitter)
