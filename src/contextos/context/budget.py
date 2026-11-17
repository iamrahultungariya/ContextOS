"""
ContextOS Adaptive Context Budget Allocator
Manages context capacity, dynamic allocations, and proactive alert thresholds.
"""

from typing import Any, Dict

class ContextBudget:
    """Calculates adaptive token allocation across context components."""

    def __init__(self, max_tokens: int = 32000, threshold: float = 0.85):
        self.max_tokens = max_tokens
        self.threshold = threshold
        self.alert_threshold_tokens = int(max_tokens * threshold)

    def estimate_tokens(self, text: str) -> int:
        """
        Deterministic, fast token estimation.
        Average token length in code/technical text is ~3.8-4.2 characters.
        """
        if not text:
            return 0
        # Heuristic: 1 token ~= 4 characters or word count * 1.3
        words = len(text.split())
        chars = len(text)
        return max(1, int(chars / 4.0))

    def is_over_threshold(self, current_tokens: int) -> bool:
        """Check if context consumption exceeds the configured alert threshold."""
        return current_tokens >= self.alert_threshold_tokens

    def calculate_allocations(self, current_tokens: int) -> Dict[str, int]:
        """
        Dynamically allocates token budgets for context compartments:
        1. Instructions & safety (reserved)
        2. Active task state & constraints (reserved)
        3. Project memory & architecture
        4. Current conversation window
        5. Historical evidence / retrieval
        6. Output headroom
        """
        remaining = max(0, self.max_tokens - current_tokens)

        # Baseline reservations
        allocations = {
            "user_instructions": min(1000, int(self.max_tokens * 0.10)),
            "active_state": min(1500, int(self.max_tokens * 0.15)),
            "project_memory": int(self.max_tokens * 0.25),
            "conversation_history": int(self.max_tokens * 0.30),
            "retrieval_evidence": int(self.max_tokens * 0.10),
            "output_headroom": int(self.max_tokens * 0.10),
            "remaining_headroom": remaining,
        }
        return allocations
