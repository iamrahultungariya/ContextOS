"""
ContextOS Context Budget Governor
Monitors and governs token consumption across the execution lifecycle.
Applies tiered threshold enforcement: Normal (>80%), Optimize (60-80%), Conserve (40-60%), Emergency (<40%).
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional
from contextos.context.budget import ContextBudget
from contextos.context.pruner import DeterministicPruner


class BudgetBand(str, Enum):
    NORMAL = "NORMAL"          # > 80% budget remaining
    OPTIMIZE = "OPTIMIZE"      # 60% - 80% budget remaining
    CONSERVE = "CONSERVE"      # 40% - 60% budget remaining
    EMERGENCY = "EMERGENCY"    # < 40% budget remaining (High context pressure)


@dataclass
class GovernorStatus:
    used_tokens: int
    max_tokens: int
    remaining_tokens: int
    remaining_percent: float
    band: BudgetBand
    recommended_action: str


class ContextBudgetGovernor:
    """Active controller that balances context pressure against execution fidelity."""

    def __init__(self, default_max_tokens: int = 32000):
        self.default_max_tokens = default_max_tokens
        self.budget = ContextBudget(max_tokens=default_max_tokens)
        self.pruner = DeterministicPruner(max_tokens=default_max_tokens)

    def assess(self, current_tokens: int, max_tokens: Optional[int] = None) -> GovernorStatus:
        limit = max_tokens or self.default_max_tokens
        remaining = max(0, limit - current_tokens)
        rem_pct = (remaining / limit) * 100.0 if limit > 0 else 0.0

        if rem_pct >= 80.0:
            band = BudgetBand.NORMAL
            action = "Maintain full retrieval fidelity. No pruning required."
        elif rem_pct >= 60.0:
            band = BudgetBand.OPTIMIZE
            action = "Optimize retrieval top_k. Strip non-essential verbose tool traces."
        elif rem_pct >= 40.0:
            band = BudgetBand.CONSERVE
            action = "Conserve budget: preserve immutable constraints and decisions; purge intermediate logs."
        else:
            band = BudgetBand.EMERGENCY
            action = "Emergency compaction: serialize working memory state snapshot to disk and compact context."

        return GovernorStatus(
            used_tokens=current_tokens,
            max_tokens=limit,
            remaining_tokens=remaining,
            remaining_percent=rem_pct,
            band=band,
            recommended_action=action,
        )

    def govern_context(
        self,
        context_payload: Dict[str, Any],
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Applies governing rules deterministically based on context pressure."""
        limit = max_tokens or self.default_max_tokens
        text_repr = str(context_payload)
        current_tokens = self.budget.estimate_tokens(text_repr)
        status = self.assess(current_tokens, limit)

        result = dict(context_payload)
        result["_governor"] = {
            "band": status.band.value,
            "remaining_percent": round(status.remaining_percent, 1),
            "action": status.recommended_action,
        }

        if status.band in (BudgetBand.NORMAL, BudgetBand.OPTIMIZE):
            return result

        # Apply deterministic pruning under pressure
        pruned = self.pruner.prune_context(result)
        pruned["_governor"] = {
            "band": status.band.value,
            "remaining_percent": round(status.remaining_percent, 1),
            "action": status.recommended_action,
            "pruned": True,
        }
        return pruned
