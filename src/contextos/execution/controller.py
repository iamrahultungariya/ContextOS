"""
ContextOS Cognitive Controller
Routes tasks to execution modes (Quick, Deep, Long-Horizon) and enforces single-model orchestration.
"""

from typing import Any, Dict, Optional
from contextos.models.enums import ExecutionMode

class CognitiveController:
    """Classifies tasks, selects appropriate execution modes, and manages user preference prompts."""

    def __init__(self):
        self.quick_keywords = [
            "typo", "rename", "minor", "comment", "format", "fix typo",
            "one line", "small change", "simple", "short question",
        ]
        self.long_horizon_keywords = [
            "phases", "multi-phase", "end-to-end", "entire platform",
            "full system", "large project", "multi-stage", "across multiple sessions",
        ]

    def route_task(
        self,
        task_description: str,
        user_preference: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Determines the execution mode based on task complexity:
        - Quick Mode: Prompts user (A/B) unless user_preference is provided.
        - Deep Mode: Automatically selected for complex engineering/architecture.
        - Long-Horizon Mode: Automatically selected for multi-stage/large initiatives.
        """
        desc_lower = task_description.lower()

        # Check Long-Horizon
        is_long_horizon = any(kw in desc_lower for kw in self.long_horizon_keywords)
        if is_long_horizon:
            return {
                "mode": ExecutionMode.LONG_HORIZON,
                "requires_user_preference_prompt": False,
                "reasoning": "Large multi-stage task requiring master plan and sequential checkpoints.",
                "prompt_text": "",
            }

        # Check Quick
        is_quick = any(kw in desc_lower for kw in self.quick_keywords) and len(task_description.split()) < 25
        if is_quick:
            if user_preference in ("A", "B", "quick", "deep"):
                selected = ExecutionMode.QUICK if user_preference in ("A", "quick") else ExecutionMode.DEEP
                return {
                    "mode": selected,
                    "requires_user_preference_prompt": False,
                    "reasoning": f"User explicitly provided preference: {user_preference}",
                    "prompt_text": "",
                }

            prompt = (
                "This task appears straightforward. Which execution approach do you prefer?\n\n"
                "A. Quick response — minimal planning and faster execution.\n"
                "B. Deep thinking — additional analysis, planning, and verification."
            )
            return {
                "mode": ExecutionMode.QUICK,
                "requires_user_preference_prompt": True,
                "reasoning": "Quick task identified; requesting user preference.",
                "prompt_text": prompt,
            }

        # Default to Deep Mode
        return {
            "mode": ExecutionMode.DEEP,
            "requires_user_preference_prompt": False,
            "reasoning": "Complex engineering task; automatically executing via Deep Mode.",
            "prompt_text": "",
        }
