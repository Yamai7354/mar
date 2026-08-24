"""Tests for the ``POST /runs/stream`` route (AR-016).

Acceptance criterion under test: "Streaming uses runtime events/output
rather than custom execution logic." These tests parse the SSE body back
into ``RuntimeEvent``s and compare the sequence against calling
``AgentRuntime.stream()`` directly over an equivalent request -- proving
the route is a thin re-encoding, not a second execution path.
"""

from __future__ import annotations

import asyncio

from agent_runtime.contracts import RuntimeEvent
from fastapi_doubles import EchoExecutor, FakeAgentResolver, build_test_app


def _parse_sse(body: str) -> list[RuntimeEvent]:
    events: list[RuntimeEvent] = []
    for block in body.strip().split("\n\n"):
        if not block.strip():
            continue
        lines = block.splitlines()
        event_line = next(line for line in lines if line.startswith("event: "))
        data_line = next(line for line in lines if line.startswith("data: "))
        event_type = event_line[len("event: ") :]
        payload = data_line[len("data: ") :]
        event = RuntimeEvent.model_validate_json(payload)
        assert event.event_type == event_type  # the SSE "event:" field must mirror the payload's own event_type
        events.append(event)
    return events


def test_stream_route_returns_server_sent_events():
    client, _ = build_test_app({"echo-agent": EchoExecutor()})
    response = client.post("/runs/stream", json={"agent_id": "echo-agent", "input": {"a": 1}})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse(response.text)
    assert len(events) > 0
    assert events[0].event_type == "RunStarted"
    assert events[-1].event_type == "RunCompleted"
    assert events[-1].payload["status"] == "succeeded"


def test_stream_route_events_match_a_direct_runtime_stream_call():
    """Same executor, same input, two separately-run requests -- the *shape*
    of the event sequence (types, in order) must match between the HTTP
    route and calling ``runtime.stream()`` directly, since the route must
    not run any custom execution logic of its own."""
    from agent_runtime.kernel import AgentRuntime, InMemoryEventPublisher

    resolver = FakeAgentResolver({"echo-agent": EchoExecutor()})

    # Direct kernel call.
    from agent_runtime.contracts import RunRequest

    direct_runtime = AgentRuntime(agent_resolver=resolver, event_publisher=InMemoryEventPublisher())
    direct_request = RunRequest(run_id="run-direct", agent_id="echo-agent", input={"a": 1})

    async def _collect_direct() -> list[RuntimeEvent]:
        return [event async for event in direct_runtime.stream(direct_request)]

    direct_events = asyncio.run(_collect_direct())

    # HTTP route call, over an independently-constructed runtime with the same shape.
    client, _ = build_test_app({"echo-agent": EchoExecutor()})
    response = client.post("/runs/stream", json={"run_id": "run-http", "agent_id": "echo-agent", "input": {"a": 1}})
    http_events = _parse_sse(response.text)

    direct_types = [event.event_type for event in direct_events]
    http_types = [event.event_type for event in http_events]
    assert direct_types == http_types
    assert len(direct_events) == len(http_events)


def test_stream_route_reports_agent_not_found_via_events_not_an_http_error():
    client, _ = build_test_app({})
    response = client.post("/runs/stream", json={"agent_id": "does-not-exist", "input": {}})
    assert response.status_code == 200  # the HTTP call succeeds; failure is communicated via events

    events = _parse_sse(response.text)
    event_types = [event.event_type for event in events]
    assert "RunFailed" in event_types
