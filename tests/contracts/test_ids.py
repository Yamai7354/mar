from agent_runtime.contracts.ids import new_event_id, new_run_id


def test_new_run_id_is_unique_and_prefixed():
    a, b = new_run_id(), new_run_id()
    assert a != b
    assert a.startswith("run_")
    assert b.startswith("run_")


def test_new_event_id_is_unique_and_prefixed():
    a, b = new_event_id(), new_event_id()
    assert a != b
    assert a.startswith("evt_")
