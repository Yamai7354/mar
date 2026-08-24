"""Tests for MemoryGateway (AR-009)."""

from __future__ import annotations

import asyncio

from agent_runtime.events import EventType
from agent_runtime.memory import InMemoryMemoryProvider, MemoryCandidate, MemoryGateway, MemoryQuery
from memory_doubles import RecordingEventPublisher, make_context


def test_retrieve_delegates_to_provider_and_publishes_memory_retrieved():
    provider = InMemoryMemoryProvider()
    context = make_context()
    asyncio.run(provider.commit(MemoryCandidate(content="hello world"), context=context))

    publisher = RecordingEventPublisher()
    gateway = MemoryGateway(provider=provider, event_publisher=publisher)

    results = asyncio.run(gateway.retrieve(MemoryQuery(text="hello"), context=context))

    assert len(results) == 1
    assert [event.event_type for event in publisher.events] == [EventType.MEMORY_RETRIEVED.value]


def test_propose_never_calls_provider_commit():
    provider = InMemoryMemoryProvider()
    context = make_context()
    publisher = RecordingEventPublisher()
    gateway = MemoryGateway(provider=provider, event_publisher=publisher)

    candidate = MemoryCandidate(content="a proposed fact")
    returned = asyncio.run(gateway.propose(candidate, context=context))

    assert returned == candidate
    assert len(provider) == 0  # nothing stored
    assert [event.event_type for event in publisher.events] == [EventType.MEMORY_PROPOSED.value]


def test_commit_calls_provider_commit_and_publishes_memory_committed():
    provider = InMemoryMemoryProvider()
    context = make_context()
    publisher = RecordingEventPublisher()
    gateway = MemoryGateway(provider=provider, event_publisher=publisher)

    result = asyncio.run(gateway.commit(MemoryCandidate(content="a committed fact"), context=context))

    assert len(provider) == 1
    assert result.content == "a committed fact"
    assert [event.event_type for event in publisher.events] == [EventType.MEMORY_COMMITTED.value]


def test_propose_then_commit_are_two_separate_deliberate_steps():
    provider = InMemoryMemoryProvider()
    context = make_context()
    publisher = RecordingEventPublisher()
    gateway = MemoryGateway(provider=provider, event_publisher=publisher)

    candidate = MemoryCandidate(content="two-phase fact")
    asyncio.run(gateway.propose(candidate, context=context))
    assert len(provider) == 0  # proposing alone never stores

    asyncio.run(gateway.commit(candidate, context=context))
    assert len(provider) == 1  # only the explicit commit stores

    assert [event.event_type for event in publisher.events] == [
        EventType.MEMORY_PROPOSED.value,
        EventType.MEMORY_COMMITTED.value,
    ]


def test_gateway_works_with_no_event_publisher_supplied():
    provider = InMemoryMemoryProvider()
    gateway = MemoryGateway(provider=provider)
    context = make_context()

    result = asyncio.run(gateway.commit(MemoryCandidate(content="x"), context=context))
    assert result.content == "x"
