"""Integrity verification and canonical serialization for CACP."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict


class IntegrityVerifier:
    @staticmethod
    def canonicalize_payload(payload: Dict[str, Any]) -> str:
        """Deterministic canonical JSON serialization: sorted keys, compact separators."""
        return json.dumps(payload, sort_keys=True, separators=(",", ":"))

    @classmethod
    def compute_payload_hash(cls, payload: Dict[str, Any]) -> str:
        canonical = cls.canonicalize_payload(payload)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @classmethod
    def verify_message(cls, msg: Any) -> bool:
        if not hasattr(msg, "integrity") or not isinstance(msg.integrity, dict):
            return False
        expected_hash = cls.compute_payload_hash(msg.payload)
        actual_hash = msg.integrity.get("payload_hash")
        return expected_hash == actual_hash
