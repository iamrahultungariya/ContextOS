import pytest
from pathlib import Path

def test_immutable_message_store_and_supersession(tmp_path: Path):
    from contextos.communication.protocol import CACPMessage
    from contextos.communication.store import ImmutableMessageStore

    store = ImmutableMessageStore(storage_dir=tmp_path)
    
    # First message
    m1 = CACPMessage(
        sender="developer", receiver="tester",
        task_id="t1", execution_id="e1",
        message_type="task_result",
        payload={"result": "version 1"}
    )
    store.append_message(m1)
    active = store.get_active_result("t1")
    assert active is not None
    assert active.message_id == m1.message_id

    # Corrected message with supersession
    m2 = CACPMessage(
        sender="developer", receiver="tester",
        task_id="t1", execution_id="e1",
        message_type="task_result",
        payload={"result": "version 2 (corrected)"},
        supersedes_message_id=m1.message_id,
        correction_reason="Fixed off-by-one error"
    )
    store.append_message(m2)

    # Active result is m2, but m1 is still safely preserved in history!
    active_after = store.get_active_result("t1")
    assert active_after is not None
    assert active_after.message_id == m2.message_id

    history = store.get_task_messages("t1")
    assert len(history) == 2
    assert history[0].message_id == m1.message_id
    assert history[1].message_id == m2.message_id

def test_duplicate_message_id_rejection(tmp_path: Path):
    from contextos.communication.protocol import CACPMessage
    from contextos.communication.store import ImmutableMessageStore

    store = ImmutableMessageStore(storage_dir=tmp_path)
    m = CACPMessage(
        message_id="fixed_id",
        sender="developer", receiver="tester",
        task_id="t1", execution_id="e1",
        payload={"result": "ok"}
    )
    store.append_message(m)
    with pytest.raises(ValueError, match="already exists"):
        store.append_message(m)
