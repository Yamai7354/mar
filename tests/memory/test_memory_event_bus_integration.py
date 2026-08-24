"""Integration: proves project rule 13 ("runtime events are not
automatically memories") concretely, using a real EventBus (AR-004) and a
real ToolBus (AR-006) alongside MemoryGateway.

Running tools through the bus publishes ToolRequested/ToolCompleted events
on the bus regardless of whether anything is listening for memory purposes.
Nothing about that activity commits a memory on its own — only a separate,
explicit decision (here: the test's own selection logic, applied to the
events a subscriber recorded) turns one into a MemoryCandidate and
proposes/commits it. Without that explicit step, the exact same tool
activity produces zero memories, which is the crux of the test.
"""

from __future__ import annotations

import asyncio

from agent_runtime.events import EventBus, EventType
from agent_runtime.memory import InMemoryMemoryProvider, MemoryCandidate, MemoryGateway
from agent_runtime.tools import Tool, ToolBus, ToolCall, ToolRegistry
from memory_doubles import make_context


async def _echo(arguments, context):
    return arguments.get("value")


def _make_tool_bus(event_bus: EventBus) -> ToolBus:
    registry = ToolRegistry()
    registry.register(Tool(name="echo", handler=_echo))
    return ToolBus(registry=registry, event_publisher=event_bus)


def test_tool_activity_alone_never_creates_a_memory():
    event_bus = EventBus()
    tool_bus = _make_tool_bus(event_bus)
    memory_provider = InMemoryMemoryProvider()
    # memory_provider exists but nothing connects tool activity to it —
    # no subscriber, no gateway call.
    context = make_context()

    asyncio.run(tool_bus.invoke(ToolCall(tool_name="echo", arguments={"value": "hi"}), context=context))

    assert len(memory_provider) == 0


def test_an_explicit_decision_can_turn_a_recorded_event_into_a_committed_memory():
    event_bus = EventBus()
    tool_bus = _make_tool_bus(event_bus)
    memory_provider = InMemoryMemoryProvider()
    gateway = MemoryGateway(provider=memory_provider, event_publisher=event_bus)
    context = make_context()

    # Merely recording ToolCompleted events is itself automatic and free —
    # this subscriber does nothing memory-related, it just observes.
    recorded: list = []
    event_bus.subscribe(recorded.append, event_types={EventType.TOOL_COMPLETED})

    asyncio.run(tool_bus.invoke(ToolCall(tool_name="echo", arguments={"value": "hi"}), context=context))
    asyncio.run(tool_bus.invoke(ToolCall(tool_name="echo", arguments={"value": "bye"}), context=context))

    assert len(recorded) == 2
    assert len(memory_provider) == 0  # recording alone still created nothing

    # The deliberate, separate decision: only the *first* recorded call
    # becomes a memory candidate (a stand-in for "a memory policy selects
    # what matters") — this is the "routed through a memory policy, never
    # automatic" step project rule 13 requires.
    chosen_event = recorded[0]
    candidate = MemoryCandidate(content=chosen_event.payload, source="tool-completed-subscriber")

    async def _propose_and_commit() -> None:
        await gateway.propose(candidate, context=context)
        assert len(memory_provider) == 0  # proposing still doesn't store
        await gateway.commit(candidate, context=context)

    asyncio.run(_propose_and_commit())

    assert len(memory_provider) == 1
