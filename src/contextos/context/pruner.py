"""Bounded context selection that fails explicitly when immutable state cannot fit."""
from copy import deepcopy
from contextos.context.budget import ContextBudget

class ContextBudgetExceeded(ValueError):
    pass

class DeterministicPruner:
    def __init__(self, max_tokens=32000):
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")
        self.budget = ContextBudget(max_tokens=max_tokens)
        self.max_tokens = max_tokens

    def prune_context(self, context_payload):
        result = deepcopy(context_payload)
        def over():
            return self.budget.estimate_tokens(str(result)) > self.max_tokens
        # Preserve immutable instruction/constraint/state keys. Remove complete
        # low-priority records rather than silently truncating instructions.
        for key in ("tool_logs", "supporting_knowledge", "execution_evidence", "indexed_files", "related_retrieval", "global_preferences", "messages", "chat_memories", "project_decisions", "project_facts"):
            if not over():
                break
            values = result.get(key)
            if not isinstance(values, list):
                if key in result:
                    result.pop(key)
                continue
            if key == "messages":
                protected = [v for v in values if isinstance(v, dict) and v.get("role") in {"system", "developer", "user"}]
                removable = [v for v in values if v not in protected]
                while over() and removable:
                    item = removable.pop(0)
                    values.remove(item)
            else:
                while over() and values:
                    values.pop()
        if over():
            raise ContextBudgetExceeded("Immutable context exceeds the estimated token budget; supply a larger budget or explicitly reduce protected state")
        return result
