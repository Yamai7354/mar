import time

from agent_runtime.contracts import RunMetadata


def test_defaults():
    meta = RunMetadata()
    assert meta.created_at is not None
    assert meta.started_at is None
    assert meta.completed_at is None
    assert meta.source == "unknown"


def test_started_sets_timestamp_once():
    meta = RunMetadata()
    started = meta.started()
    assert started.started_at is not None

    time.sleep(0.01)
    started_again = started.started()
    assert started_again.started_at == started.started_at  # no-op if already set


def test_completed_sets_timestamp_once():
    meta = RunMetadata()
    completed = meta.completed()
    assert completed.completed_at is not None
    assert completed.completed() is completed or completed.completed().completed_at == completed.completed_at
