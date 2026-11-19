import pytest

def test_ack_handler_and_idempotency():
    from contextos.communication.ack import AcknowledgementHandler, AckState
    from contextos.communication.retry import RetryManager

    ack_mgr = AcknowledgementHandler()
    ack = ack_mgr.create_ack(message_id="m123", state=AckState.VALIDATED)
    assert ack["original_message_id"] == "m123"
    assert ack["state"] == AckState.VALIDATED

    retry_mgr = RetryManager(max_retries=3)
    assert retry_mgr.is_duplicate("key_1") is False
    retry_mgr.record_operation("key_1")
    assert retry_mgr.is_duplicate("key_1") is True
    assert retry_mgr.should_retry(attempts=1) is True
    assert retry_mgr.should_retry(attempts=3) is False

def test_retry_backoff_calculation():
    from contextos.communication.retry import RetryManager

    retry_mgr = RetryManager(base_delay_ms=100, max_retries=5)
    d1 = retry_mgr.compute_backoff_ms(attempt=1)
    d2 = retry_mgr.compute_backoff_ms(attempt=2)
    assert d1 > 0
    assert d2 >= d1
