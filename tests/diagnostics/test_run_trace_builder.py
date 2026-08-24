"""Tests for build_run_trace(s) (AR-015): status inference, lineage, policy decisions."""

from __future__ import annotations

import pytest

from agent_runtime.diagnostics import AmbiguousRootRunError, build_run_trace, build_run_traces
from agent_runtime.events import EventType
from diagnostics_doubles import event, run_lifecycle_events


def test_build_run_trace_raises_on_empty_events():
    with pytest.raises(ValueError):
        build_run_trace([])


def test_status_inferred_from_terminal_status_payload():
    events = run_lifecycle_events(run_id="r1", start=0.0, end=1.0, status="succeeded")
    trace = build_run_trace(events, root_run_id="r1")
    assert trace.status == "succeeded"


def test_status_inferred_as_cancelled_when_no_status_payload_key():
    events = [
        event(run_id="r1", event_type=EventType.RUN_STARTED.value, seconds=0.0),
        event(run_id="r1", event_type=EventType.RUN_CANCELLED.value, seconds=0.5, payload={"reason": "cancelled_before_start"}),
    ]
    trace = build_run_trace(events, root_run_id="r1")
    assert trace.status == "cancelled"


def test_status_is_in_progress_when_no_terminal_event_present():
    events = [event(run_id="r1", event_type=EventType.RUN_STARTED.value, seconds=0.0)]
    trace = build_run_trace(events, root_run_id="r1")
    assert trace.status == "in_progress"


def test_root_run_id_omitted_infers_the_single_root():
    events = run_lifecycle_events(run_id="r1", start=0.0, end=1.0)
    trace = build_run_trace(events)
    assert trace.run_id == "r1"


def test_ambiguous_root_without_root_run_id_raises():
    events = [
        *run_lifecycle_events(run_id="r1", start=0.0, end=1.0),
        *run_lifecycle_events(run_id="r2", start=0.0, end=1.0),
    ]
    with pytest.raises(AmbiguousRootRunError):
        build_run_trace(events)


def test_unknown_root_run_id_raises_value_error():
    events = run_lifecycle_events(run_id="r1", start=0.0, end=1.0)
    with pytest.raises(ValueError):
        build_run_trace(events, root_run_id="does-not-exist")


def test_child_run_nested_under_parent():
    events = [
        *run_lifecycle_events(run_id="parent", start=0.0, end=2.0),
        *run_lifecycle_events(run_id="child", parent_run_id="parent", start=0.5, end=1.5),
    ]
    trace = build_run_trace(events, root_run_id="parent")

    assert len(trace.children) == 1
    assert trace.children[0].run_id == "child"
    assert trace.children[0].parent_run_id == "parent"


def test_grandchild_nests_two_levels_deep():
    events = [
        *run_lifecycle_events(run_id="top", start=0.0, end=3.0),
        *run_lifecycle_events(run_id="mid", parent_run_id="top", start=0.5, end=2.5),
        *run_lifecycle_events(run_id="leaf", parent_run_id="mid", start=1.0, end=2.0),
    ]
    trace = build_run_trace(events, root_run_id="top")

    assert trace.children[0].run_id == "mid"
    assert trace.children[0].children[0].run_id == "leaf"


def test_a_run_whose_parent_is_not_in_the_given_events_is_its_own_root():
    # Simulates being handed only a subtree's events (e.g. just one child run's history).
    events = run_lifecycle_events(run_id="child", parent_run_id="some-parent-not-in-this-history", start=0.0, end=1.0)
    trace = build_run_trace(events)
    assert trace.run_id == "child"
    assert trace.parent_run_id == "some-parent-not-in-this-history"
    assert trace.children == []


def test_policy_decisions_extracted_with_stage_and_verdict():
    events = [
        *run_lifecycle_events(run_id="r1", start=0.0, end=1.0),
        event(
            run_id="r1",
            event_type=EventType.POLICY_EVALUATED.value,
            seconds=0.1,
            payload={"stage": "pre_run", "action": "run", "allowed": True, "policy_id": "p1", "reason": "ok"},
        ),
    ]
    trace = build_run_trace(events, root_run_id="r1")

    assert len(trace.policy_decisions) == 1
    decision = trace.policy_decisions[0]
    assert decision.stage == "pre_run"
    assert decision.allowed is True
    assert decision.policy_id == "p1"


def test_build_run_traces_returns_every_run_present():
    events = [
        *run_lifecycle_events(run_id="parent", start=0.0, end=2.0),
        *run_lifecycle_events(run_id="child", parent_run_id="parent", start=0.5, end=1.5),
    ]
    traces = build_run_traces(events)
    assert set(traces.keys()) == {"parent", "child"}
    assert traces["parent"].children[0].run_id == "child"


def test_timeline_is_sorted_by_timestamp_regardless_of_input_order():
    started = event(run_id="r1", event_type=EventType.RUN_STARTED.value, seconds=0.0)
    completed = event(run_id="r1", event_type=EventType.RUN_COMPLETED.value, seconds=1.0, payload={"status": "succeeded"})
    trace = build_run_trace([completed, started], root_run_id="r1")  # out of order on purpose
    assert [e.event_type for e in trace.timeline] == [started.event_type, completed.event_type]
