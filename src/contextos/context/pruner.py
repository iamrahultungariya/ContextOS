"""
ContextOS Deterministic Loss-Aware Context Pruner
Enforces Section 8.2 priority hierarchy, ensuring critical instructions and constraints are never dropped.
"""

from typing import Any, Dict, List
from contextos.context.budget import ContextBudget

class DeterministicPruner:
    """Prunes context deterministically according to strict specification priorities."""

    def __init__(self, max_tokens: int = 32000):
        self.budget = ContextBudget(max_tokens=max_tokens)
        self.max_tokens = max_tokens

    def prune_context(self, context_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prunes context components in reverse priority order:
        Removes lowest priority items first until token budget is satisfied.
        Priority preservation:
        1. User instructions (IMMUTABLE)
        2. Constraints (IMMUTABLE)
        3. Active task state (IMMUTABLE)
        4. Verified project facts (high)
        5. Decisions (medium)
        6. Supporting knowledge (low)
        7. Verbose tool outputs / logs (first to be pruned / truncated)
        """
        result = dict(context_payload)

        # Calculate current estimated tokens
        def total_tokens(d: Dict[str, Any]) -> int:
            text = str(d)
            return self.budget.estimate_tokens(text)

        if total_tokens(result) <= self.max_tokens:
            return result

        # Step 1: Strip or truncate verbose tool logs / debug outputs (Priority 9)
        if "tool_logs" in result:
            tool_logs = result["tool_logs"]
            if isinstance(tool_logs, list):
                truncated_logs = []
                for log in tool_logs:
                    if len(str(log)) > 200:
                        truncated_logs.append(str(log)[:200] + "... [TRUNCATED VERBOSE TOOL LOG]")
                    else:
                        truncated_logs.append(log)
                result["tool_logs"] = truncated_logs

        if total_tokens(result) <= self.max_tokens:
            return result

        # Step 2: Remove tool logs completely if still over
        if "tool_logs" in result:
            result["tool_logs"] = []

        if total_tokens(result) <= self.max_tokens:
            return result

        # Step 3: Prune low-relevance supporting knowledge (Priority 8)
        if "supporting_knowledge" in result:
            result["supporting_knowledge"] = []

        if total_tokens(result) <= self.max_tokens:
            return result

        # Step 4: Truncate execution evidence (Priority 7)
        if "execution_evidence" in result:
            result["execution_evidence"] = result["execution_evidence"][:2]

        return result
