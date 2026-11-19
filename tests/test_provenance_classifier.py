import pytest

def test_evidence_trust_and_conflict_classification():
    from contextos.communication.provenance import EvidenceTrustClassifier, TrustStatus

    classifier = EvidenceTrustClassifier()

    # Fact with independent verification proof
    status_verified = classifier.classify(source_ids=["src_1"], verified_externally=True)
    assert status_verified == TrustStatus.VERIFIED

    # Fact supported by sources but not independently verified
    status_supported = classifier.classify(source_ids=["src_1"], verified_externally=False)
    assert status_supported == TrustStatus.SUPPORTED

    # No sources
    status_unverified = classifier.classify(source_ids=[], verified_externally=False)
    assert status_unverified == TrustStatus.UNVERIFIED

    # Conflicting statements
    conflict_status = classifier.resolve_conflict(
        fact_a="Max connection pool size is 20",
        fact_b="Max connection pool size is 50"
    )
    assert conflict_status == TrustStatus.CONFLICTED
