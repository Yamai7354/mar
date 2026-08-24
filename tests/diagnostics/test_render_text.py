"""Tests for render_text (AR-015)."""

from __future__ import annotations

from agent_runtime.diagnostics import build_run_trace, render_text
from agent_runtime.events import EventType
from diagnostics_doubles import event, run_lifecycle_events


def test_renders_run_header_with_status():
    trace = build_run_trace(run_lifecycle_events(run_id="r1", start=0.0, end=1.0), root_run_id="r1")
    text = render_text(trace)
    assert "RUN r1 (succeeded)" in text


def test_renders_tool_call_span_with_name_and_duration():
    events = [
        *run_lifecycle_events(run_id="r1", start=0.0, end=1.0),
        event(run_id="r1", event_type=EventType.TOOL_REQUESTED.value, seconds=0.1, payload={"call_id": "a", "tool_name": "clock"}),
        event(run_id="r1", event_type=EventType.TOOL_COMPLETED.value, seconds=0.2, payload={"call_id": "a", "tool_name": "clock"}),
    ]
    text = render_text(build_run_trace(events, root_run_id="r1"))
    assert "tool_call: clock" in text
    assert "100.0ms" in text


def test_renders_nested_children_indented_deeper_than_parent():
    events = [
        *run_lifecycle_events(run_id="parent", start=0.0, end=2.0),
        *run_lifecycle_events(run_id="child", parent_run_id="parent", start=0.5, end=1.5),
    ]
    text = render_text(build_run_trace(events, root_run_id="parent"))
    lines = text.splitlines()
    parent_line = next(line for line in lines if "RUN parent" in line)
    child_line = next(line for line in lines if "RUN child" in line)
    parent_indent = len(parent_line) - len(parent_line.lstrip(" "))
    child_indent = len(child_line) - len(child_line.lstrip(" "))
    assert child_indent > parent_indent


def test_renders_policy_decision_verdict():
    events = [
        *run_lifecycle_events(run_id="r1", start=0.0, end=1.0),
        event(
            run_id="r1",
            event_type=EventType.POLICY_EVALUATED.value,
            seconds=0.1,
            payload={"stage": "pre_run", "action": "run", "allowed": False, "policy_id": "deny-all", "reason": "no"},
        ),
    ]
    text = render_text(build_run_trace(events, root_run_id="r1"))
    assert "deny" in text
    assert "deny-all" in text
