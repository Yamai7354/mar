"""Tests for span matching (via build_run_traces) (AR-015)."""

from __future__ import annotations

from agent_runtime.diagnostics import build_run_trace
from agent_runtime.events import EventType
from diagnostics_doubles import event, run_lifecycle_events


def test_context_assembly_span_is_matched_and_timed():
    events = [
        *run_lifecycle_events(run_id="r1", start=0.0, end=1.0),
        event(run_id="r1", event_type=EventType.CONTEXT_REQUESTED.value, seconds=0.1),
        event(run_id="r1", event_type=EventType.CONTEXT_ASSEMBLED.value, seconds=0.4, payload={"fragment_count": 3}),
    ]
    trace = build_run_trace(events, root_run_id="r1")

    spans = [s for s in trace.spans if s.component == "context_assembly"]
    assert len(spans) == 1
    span = spans[0]
    assert span.duration_seconds == 0.3
    assert span.metadata["fragment_count"] == 3


def test_tool_call_spans_matched_by_call_id_even_when_interleaved():
    events = [
        *run_lifecycle_events(run_id="r1", start=0.0, end=1.0),
        event(run_id="r1", event_type=EventType.TOOL_REQUESTED.value, seconds=0.1, payload={"call_id": "a", "tool_name": "first"}),
        event(run_id="r1", event_type=EventType.TOOL_REQUESTED.value, seconds=0.2, payload={"call_id": "b", "tool_name": "second"}),
        event(run_id="r1", event_type=EventType.TOOL_COMPLETED.value, seconds=0.3, payload={"call_id": "a", "tool_name": "first", "status": "succeeded"}),
        event(run_id="r1", event_type=EventType.TOOL_COMPLETED.value, seconds=0.5, payload={"call_id": "b", "tool_name": "second", "status": "succeeded"}),
    ]
    trace = build_run_trace(events, root_run_id="r1")

    spans = {s.metadata["tool_name"]: s for s in trace.spans if s.component == "tool_call"}
    assert len(spans) == 2
    assert round(spans["first"].duration_seconds, 5) == 0.2
    assert round(spans["second"].duration_seconds, 5) == 0.3


def test_span_without_an_observed_end_is_incomplete_not_dropped():
    events = [
        *run_lifecycle_events(run_id="r1", start=0.0, end=1.0),
        event(run_id="r1", event_type=EventType.TOOL_REQUESTED.value, seconds=0.1, payload={"call_id": "a"}),
        # no matching TOOL_COMPLETED in this history
    ]
    trace = build_run_trace(events, root_run_id="r1")

    spans = [s for s in trace.spans if s.component == "tool_call"]
    assert len(spans) == 1
    assert spans[0].ended_at is None
    assert spans[0].duration_seconds is None


def test_run_span_reflected_in_trace_timing():
    events = run_lifecycle_events(run_id="r1", start=0.0, end=2.5)
    trace = build_run_trace(events, root_run_id="r1")

    assert trace.duration_seconds == 2.5
    assert trace.started_at is not None and trace.ended_at is not None
