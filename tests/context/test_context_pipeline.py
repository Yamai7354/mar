"""Tests for ContextPipeline (AR-008)."""

from __future__ import annotations

import asyncio

import pytest

from agent_runtime.context import ContextProviderNotFoundError, ContextProviderRegistry, ContextPipeline
from agent_runtime.events import EventType
from context_doubles import CountingProvider, FailingProvider, RecordingEventPublisher, make_context


def test_assemble_calls_providers_in_the_given_order_and_concatenates_fragments():
    registry = ContextProviderRegistry()
    registry.register("first", CountingProvider("first"))
    registry.register("second", CountingProvider("second"))
    pipeline = ContextPipeline(registry=registry)

    fragments = asyncio.run(pipeline.assemble(["first", "second"], context=make_context()))

    assert [fragment.source for fragment in fragments] == ["first", "second"]


def test_assemble_reordering_provider_names_reorders_the_output():
    registry = ContextProviderRegistry()
    registry.register("first", CountingProvider("first"))
    registry.register("second", CountingProvider("second"))
    pipeline = ContextPipeline(registry=registry)

    fragments = asyncio.run(pipeline.assemble(["second", "first"], context=make_context()))

    assert [fragment.source for fragment in fragments] == ["second", "first"]


def test_assemble_only_calls_the_named_subset():
    registry = ContextProviderRegistry()
    a = CountingProvider("a")
    b = CountingProvider("b")
    registry.register("a", a)
    registry.register("b", b)
    pipeline = ContextPipeline(registry=registry)

    asyncio.run(pipeline.assemble(["a"], context=make_context()))

    assert a.calls == 1
    assert b.calls == 0


def test_assemble_sorts_by_priority_across_providers():
    registry = ContextProviderRegistry()
    registry.register("low", CountingProvider("low", priority=10))
    registry.register("high", CountingProvider("high", priority=1))
    pipeline = ContextPipeline(registry=registry)

    # registration/call order is low-then-high, but priority should reorder the result
    fragments = asyncio.run(pipeline.assemble(["low", "high"], context=make_context()))

    assert [fragment.source for fragment in fragments] == ["high", "low"]


def test_assemble_equal_priority_preserves_call_order():
    registry = ContextProviderRegistry()
    registry.register("a", CountingProvider("a"))
    registry.register("b", CountingProvider("b"))
    pipeline = ContextPipeline(registry=registry)

    fragments = asyncio.run(pipeline.assemble(["a", "b"], context=make_context()))

    assert [fragment.source for fragment in fragments] == ["a", "b"]


def test_assemble_unknown_provider_name_raises():
    pipeline = ContextPipeline(registry=ContextProviderRegistry())
    with pytest.raises(ContextProviderNotFoundError):
        asyncio.run(pipeline.assemble(["missing"], context=make_context()))


def test_assemble_propagates_a_providers_exception():
    registry = ContextProviderRegistry()
    registry.register("broken", FailingProvider(RuntimeError("boom")))
    pipeline = ContextPipeline(registry=registry)

    with pytest.raises(RuntimeError, match="boom"):
        asyncio.run(pipeline.assemble(["broken"], context=make_context()))


def test_assemble_emits_context_requested_and_context_assembled_events():
    registry = ContextProviderRegistry()
    registry.register("a", CountingProvider("a"))
    publisher = RecordingEventPublisher()
    pipeline = ContextPipeline(registry=registry, event_publisher=publisher)

    asyncio.run(pipeline.assemble(["a"], context=make_context()))

    event_types = [event.event_type for event in publisher.events]
    assert event_types == [EventType.CONTEXT_REQUESTED.value, EventType.CONTEXT_ASSEMBLED.value]
    assembled_payload = publisher.events[1].payload
    assert assembled_payload["fragment_count"] == 1


def test_assemble_with_no_provider_names_returns_empty_and_still_emits_events():
    publisher = RecordingEventPublisher()
    pipeline = ContextPipeline(registry=ContextProviderRegistry(), event_publisher=publisher)

    fragments = asyncio.run(pipeline.assemble([], context=make_context()))

    assert fragments == ()
    assert len(publisher.events) == 2
