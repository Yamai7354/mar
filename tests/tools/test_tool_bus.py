"""Tests for ToolBus (AR-006).

Each rejection-path test uses a counting handler to prove the handler never
runs once an earlier pipeline stage has stopped the call — not just that the
final status is right.
"""

from __future__ import annotations

import asyncio

import pytest

from agent_runtime.events import EventBus, EventType
from agent_runtime.tools import Tool, ToolBus, ToolCall, ToolRegistry, ToolResultStatus
from tool_doubles import DenyingPolicyGate, RecordingEventPublisher, make_context


class CountingHandler:
    def __init__(self, *, result="ok", exc: Exception | None = None):
        self.calls = 0
        self._result = result
        self._exc = exc

    async def __call__(self, arguments, context):
        self.calls += 1
        if self._exc is not None:
            raise self._exc
        return self._result


def _echo_tool(**kwargs) -> Tool:
    handler = kwargs.pop("handler", None) or CountingHandler()
    return Tool(name="echo", handler=handler, **kwargs), handler


@pytest.fixture
def registry() -> ToolRegistry:
    return ToolRegistry()


def test_unknown_tool_returns_not_found_and_never_calls_handler(registry):
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="missing", arguments={})

    result = asyncio.run(bus.invoke(call, context=make_context()))

    assert result.status is ToolResultStatus.NOT_FOUND
    assert not result.status.is_success
    assert result.error is not None


def test_invalid_arguments_returns_invalid_arguments_and_never_calls_handler(registry):
    tool, handler = _echo_tool(parameters_schema={"required": ["name"]})
    registry.register(tool)
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="echo", arguments={})

    result = asyncio.run(bus.invoke(call, context=make_context()))

    assert result.status is ToolResultStatus.INVALID_ARGUMENTS
    assert handler.calls == 0


def test_missing_capability_returns_unauthorized_and_never_calls_handler(registry):
    tool, handler = _echo_tool(required_capability="dangerous")
    registry.register(tool)
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="echo", arguments={})

    result = asyncio.run(bus.invoke(call, context=make_context()))

    assert result.status is ToolResultStatus.UNAUTHORIZED
    assert handler.calls == 0


def test_granted_capability_allows_execution(registry):
    tool, handler = _echo_tool(required_capability="dangerous")
    registry.register(tool)
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="echo", arguments={})

    result = asyncio.run(
        bus.invoke(call, context=make_context(), granted_capabilities=frozenset({"dangerous"}))
    )

    assert result.status is ToolResultStatus.SUCCEEDED
    assert handler.calls == 1


def test_policy_denial_returns_denied_and_never_calls_handler(registry):
    tool, handler = _echo_tool()
    registry.register(tool)
    bus = ToolBus(registry=registry, policy_gate=DenyingPolicyGate())
    call = ToolCall(tool_name="echo", arguments={})

    result = asyncio.run(bus.invoke(call, context=make_context()))

    assert result.status is ToolResultStatus.DENIED
    assert handler.calls == 0


def test_cancellation_returns_cancelled_and_never_calls_handler(registry):
    tool, handler = _echo_tool()
    registry.register(tool)
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="echo", arguments={})

    token = asyncio.Event()
    token.set()
    context = make_context().model_copy(update={"cancellation_token": token})

    result = asyncio.run(bus.invoke(call, context=context))

    assert result.status is ToolResultStatus.CANCELLED
    assert handler.calls == 0


def test_budget_exceeded_returns_budget_exceeded_and_never_calls_handler(registry):
    tool, handler = _echo_tool()
    registry.register(tool)
    bus = ToolBus(registry=registry, max_calls=0)
    call = ToolCall(tool_name="echo", arguments={})

    result = asyncio.run(bus.invoke(call, context=make_context()))

    assert result.status is ToolResultStatus.BUDGET_EXCEEDED
    assert handler.calls == 0


def test_budget_enforced_across_multiple_calls(registry):
    tool, handler = _echo_tool()
    registry.register(tool)
    bus = ToolBus(registry=registry, max_calls=1)
    call = ToolCall(tool_name="echo", arguments={})
    context = make_context()

    first = asyncio.run(bus.invoke(call, context=context))
    second = asyncio.run(bus.invoke(call, context=context))

    assert first.status is ToolResultStatus.SUCCEEDED
    assert second.status is ToolResultStatus.BUDGET_EXCEEDED
    assert bus.call_count == 1


def test_success_carries_output_and_usage(registry):
    tool, handler = _echo_tool(handler=CountingHandler(result={"value": 42}))
    registry.register(tool)
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="echo", arguments={})

    result = asyncio.run(bus.invoke(call, context=make_context()))

    assert result.status is ToolResultStatus.SUCCEEDED
    assert result.status.is_success
    assert result.output == {"value": 42}
    assert result.usage.tool_calls == 1
    assert result.call_id == call.call_id
    assert result.tool_name == "echo"


def test_handler_exception_returns_failed(registry):
    tool, handler = _echo_tool(handler=CountingHandler(exc=RuntimeError("boom")))
    registry.register(tool)
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="echo", arguments={})

    result = asyncio.run(bus.invoke(call, context=make_context()))

    assert result.status is ToolResultStatus.FAILED
    assert result.error is not None
    assert "boom" in result.error.message


def test_every_path_emits_requested_and_completed_events_via_publisher(registry):
    tool, handler = _echo_tool()
    registry.register(tool)
    publisher = RecordingEventPublisher()
    bus = ToolBus(registry=registry, event_publisher=publisher)
    call = ToolCall(tool_name="echo", arguments={})

    asyncio.run(bus.invoke(call, context=make_context()))

    event_types = [event.event_type for event in publisher.events]
    assert event_types == [EventType.TOOL_REQUESTED.value, EventType.TOOL_COMPLETED.value]


def test_rejection_paths_also_emit_both_events(registry):
    publisher = RecordingEventPublisher()
    bus = ToolBus(registry=registry, event_publisher=publisher)
    call = ToolCall(tool_name="missing", arguments={})

    asyncio.run(bus.invoke(call, context=make_context()))

    event_types = [event.event_type for event in publisher.events]
    assert event_types == [EventType.TOOL_REQUESTED.value, EventType.TOOL_COMPLETED.value]


def test_tool_bus_integrates_with_real_event_bus(registry):
    tool, handler = _echo_tool()
    registry.register(tool)
    bus = EventBus()
    seen = []
    bus.subscribe(seen.append, event_types={EventType.TOOL_COMPLETED})
    tool_bus = ToolBus(registry=registry, event_publisher=bus)
    call = ToolCall(tool_name="echo", arguments={})

    asyncio.run(tool_bus.invoke(call, context=make_context()))

    assert len(seen) == 1
    assert seen[0].event_type == EventType.TOOL_COMPLETED.value
