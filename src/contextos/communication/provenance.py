"""ContextOS Evidence and Trust Classification."""

from __future__ import annotations

from enum import Enum
from typing import List, Optional


class TrustStatus(str, Enum):
    VERIFIED = "VERIFIED"      # Independently validated against evidence/source
    SUPPORTED = "SUPPORTED"    # Reliable supporting evidence exists
    UNVERIFIED = "UNVERIFIED"  # Not independently checked
    CONFLICTED = "CONFLICTED"  # Evidence disagrees
    REJECTED = "REJECTED"      # Invalid or unsupported


class EvidenceTrustClassifier:
    def classify(
        self,
        source_ids: Optional[List[str]] = None,
        verified_externally: bool = False,
        is_rejected: bool = False
    ) -> TrustStatus:
        if is_rejected:
            return TrustStatus.REJECTED
        if verified_externally:
            return TrustStatus.VERIFIED
        if source_ids and len(source_ids) > 0:
            return TrustStatus.SUPPORTED
        return TrustStatus.UNVERIFIED

    def resolve_conflict(self, fact_a: str, fact_b: str) -> TrustStatus:
        """When two contradictory statements are discovered, mark CONFLICTED without dropping either."""
        if fact_a.strip().lower() != fact_b.strip().lower():
            return TrustStatus.CONFLICTED
        return TrustStatus.SUPPORTED
