import pytest

def test_cacp_message_envelope_and_canonical_integrity():
    from contextos.communication.protocol import CACPMessage
    from contextos.communication.integrity import IntegrityVerifier

    msg = CACPMessage(
        sender="researcher",
        receiver="architect",
        task_id="t-1",
        execution_id="e-1",
        message_type="task_result",
        payload={"status": "completed", "findings": ["Evidence A", "Evidence B"]}
    )
    assert msg.protocol == "CACP"
    assert msg.protocol_version == "1.0"
    assert msg.integrity["algorithm"] == "SHA-256"
    assert msg.integrity["payload_hash"] is not None

    # Integrity check
    verifier = IntegrityVerifier()
    assert verifier.verify_message(msg) is True

    # Tampering with payload must fail verification
    msg.payload["status"] = "tampered"
    assert verifier.verify_message(msg) is False

def test_cacp_message_serialization():
    from contextos.communication.protocol import CACPMessage
    from contextos.communication.integrity import IntegrityVerifier

    msg = CACPMessage(
        sender="planner",
        receiver="developer",
        task_id="t-2",
        execution_id="e-2",
        message_type="task_assignment",
        payload={"task": "implement", "priority": 1}
    )
    canonical = IntegrityVerifier.canonicalize_payload(msg.payload)
    assert isinstance(canonical, str)
    assert ":" in canonical
