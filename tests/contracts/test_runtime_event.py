import json

from agent_runtime.contracts import RuntimeEvent


def test_runtime_event_minimal_creation_generates_id_and_timestamp():
    event = RuntimeEvent(run_id="run_abc", source="kernel", event_type="RunStarted")
    assert event.event_id.startswith("evt_")
    assert event.timestamp is not None
    assert event.parent_run_id is None


def test_runtime_event_carries_lineage():
    event = RuntimeEvent(
        run_id="run_child",
        parent_run_id="run_parent",
        source="kernel",
        event_type="RunStarted",
        payload={"agent_id": "researcher"},
    )
    assert event.run_id == "run_child"
    assert event.parent_run_id == "run_parent"


def test_runtime_event_is_json_serializable():
    event = RuntimeEvent(run_id="run_abc", source="kernel", event_type="RunCompleted", payload={"ok": True})
    raw = event.model_dump_json()
    parsed = json.loads(raw)
    assert parsed["run_id"] == "run_abc"
    assert parsed["event_type"] == "RunCompleted"
    assert parsed["payload"] == {"ok": True}
