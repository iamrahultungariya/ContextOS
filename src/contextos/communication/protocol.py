"""ContextOS Agent Communication Protocol (CACP 1.0) Envelope."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from .integrity import IntegrityVerifier


class CACPMessage(BaseModel):
    protocol: str = "CACP"
    protocol_version: str = "1.0"

    message_id: str = Field(default_factory=lambda: f"msg-{uuid.uuid4().hex[:12]}")
    task_id: str
    execution_id: str

    sender: str
    receiver: str
    message_type: str = "task_result"  # task_assignment | task_result | acknowledgement | error

    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    payload: Dict[str, Any] = Field(default_factory=dict)
    provenance: Dict[str, Any] = Field(
        default_factory=lambda: {"source_ids": [], "verification_status": "unverified"}
    )
    integrity: Dict[str, Any] = Field(default_factory=dict)

    supersedes_message_id: Optional[str] = None
    correction_reason: Optional[str] = None

    def __init__(self, **data: Any):
        super().__init__(**data)
        if "integrity" not in data or not self.integrity:
            hash_val = IntegrityVerifier.compute_payload_hash(self.payload)
            self.integrity = {
                "algorithm": "SHA-256",
                "payload_hash": hash_val
            }
