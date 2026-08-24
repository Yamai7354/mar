"""Integration: a KGKMemoryAdapter, wrapped in AR-009's MemoryGateway, runs
the full propose/commit/retrieve cycle through the exact same seam any
other MemoryProvider uses — proving the adapter is a real drop-in
MemoryProvider, not just structurally similar to one.
"""

from __future__ import annotations

import asyncio

from agent_runtime.adapters.kgk import KGKMemoryAdapter
from agent_runtime.events import EventBus, EventType
from agent_runtime.memory import MemoryCandidate, MemoryGateway, MemoryQuery
from kgk_doubles import FakeKGKClient, make_context


def test_memory_gateway_commits_through_the_kgk_adapter():
    client = FakeKGKClient()
    adapter = KGKMemoryAdapter(client)
    event_bus = EventBus()
    gateway = MemoryGateway(provider=adapter, event_publisher=event_bus)
    context = make_context()

    seen = []
    event_bus.subscribe(seen.append, event_types={EventType.MEMORY_COMMITTED})

    result = asyncio.run(gateway.commit(MemoryCandidate(content="via kgk", source="test"), context=context))

    assert result.content == "via kgk"
    assert len(client.ingest_calls) == 1
    assert len(seen) == 1


def test_memory_gateway_retrieves_through_the_kgk_adapter():
    client = FakeKGKClient()
    adapter = KGKMemoryAdapter(client)
    gateway = MemoryGateway(provider=adapter)
    context = make_context()

    results = asyncio.run(gateway.retrieve(MemoryQuery(text="anything", top_k=2), context=context))

    assert len(results) == 2
    assert len(client.query_calls) == 1
