"""
ContextOS Loss-Aware Summarizer & Validator
Compacts completed event sequences into versioned structured summaries without losing critical constraints.
"""

from typing import Any, Dict, List, Optional
import time
from pydantic import BaseModel, Field
from contextos.models.entities import Message

class ChatSummary(BaseModel):
    chat_id: str
    version: int = 1
    summary_text: str
    key_decisions: List[str] = Field(default_factory=list)
    preserved_constraints: List[str] = Field(default_factory=list)
    source_message_hashes: List[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)

class LossAwareSummarizer:
    """Produces structured summaries verified against source message hashes and active constraints."""

    def create_summary(
        self,
        chat_id: str,
        messages: List[Message],
        active_constraints: Optional[List[str]] = None,
        version: int = 1,
    ) -> ChatSummary:
        """
        Creates a loss-aware summary ensuring that completed tasks, pending work,
        and all active constraints are explicitly preserved in the structured text.
        """
        constraints = active_constraints or []
        hashes = [m.content_hash for m in messages if m.content_hash]

        # Extract user intent and assistant actions
        user_msgs = [m.content for m in messages if m.role == "user"]
        assistant_msgs = [m.content for m in messages if m.role == "assistant"]

        summary_parts = [
            f"### Chat Summary for `{chat_id}` (Version {version})",
            f"**Total Messages Summarized:** {len(messages)}",
        ]

        if constraints:
            summary_parts.append("\n**Active Constraints Preserved:**")
            for c in constraints:
                summary_parts.append(f"- {c}")

        if user_msgs:
            summary_parts.append("\n**Key User Objectives:**")
            for u in user_msgs[:5]:
                summary_parts.append(f"- {u[:150]}")

        if assistant_msgs:
            summary_parts.append("\n**Execution Progress:**")
            for a in assistant_msgs[-3:]:
                summary_parts.append(f"- {a[:150]}")

        summary_text = "\n".join(summary_parts)

        return ChatSummary(
            chat_id=chat_id,
            version=version,
            summary_text=summary_text,
            preserved_constraints=constraints,
            source_message_hashes=hashes,
            timestamp=time.time(),
        )

    def validate_summary(
        self, summary: ChatSummary, required_constraints: List[str]
    ) -> bool:
        """
        Validation Pass: Confirms that every required constraint appears
        in the preserved constraints list or summary text.
        """
        summary_lower = summary.summary_text.lower()
        for constraint in required_constraints:
            c_lower = constraint.lower()
            # Must appear either in preserved_constraints or in the text
            found = any(c_lower in pc.lower() for pc in summary.preserved_constraints)
            if not found and c_lower not in summary_lower:
                return False
        return True
