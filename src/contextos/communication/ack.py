"""ContextOS Acknowledgement Protocol."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional


class AckState(str, Enum):
    RECEIVED = "RECEIVED"
    VALIDATED = "VALIDATED"
    REJECTED = "REJECTED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"


class AcknowledgementHandler:
    def create_ack(
        self,
        message_id: str,
        state: AckState = AckState.RECEIVED,
        details: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        return {
            "type": "acknowledgement",
            "original_message_id": message_id,
            "state": state,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "details": details or {}
        }
