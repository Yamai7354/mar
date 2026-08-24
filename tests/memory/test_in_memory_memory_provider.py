"""Tests for InMemoryMemoryProvider (AR-009)."""

from __future__ import annotations

import asyncio

from agent_runtime.memory import InMemoryMemoryProvider, MemoryCandidate, MemoryQuery
from memory_doubles import make_context


def test_commit_then_retrieve_by_text():
    provider = InMemoryMemoryProvider()
    context = make_context()

    asyncio.run(provider.commit(MemoryCandidate(content="the cat sat on the mat"), context=context))
    asyncio.run(provider.commit(MemoryCandidate(content="rockets launch into orbit"), context=context))

    results = asyncio.run(provider.retrieve(MemoryQuery(text="cat mat"), context=context))

    assert len(results) == 1
    assert "cat" in results[0].content
    assert results[0].score is not None
    assert results[0].score > 0


def test_retrieve_with_no_query_text_returns_most_recent():
    provider = InMemoryMemoryProvider()
    context = make_context()

    asyncio.run(provider.commit(MemoryCandidate(content="first"), context=context))
    asyncio.run(provider.commit(MemoryCandidate(content="second"), context=context))
    asyncio.run(provider.commit(MemoryCandidate(content="third"), context=context))

    results = asyncio.run(provider.retrieve(MemoryQuery(top_k=2), context=context))

    assert [result.content for result in results] == ["third", "second"]


def test_retrieve_respects_top_k():
    provider = InMemoryMemoryProvider()
    context = make_context()

    for i in range(5):
        asyncio.run(provider.commit(MemoryCandidate(content=f"item apple {i}"), context=context))

    results = asyncio.run(provider.retrieve(MemoryQuery(text="apple", top_k=2), context=context))

    assert len(results) == 2


def test_retrieve_no_matches_returns_empty():
    provider = InMemoryMemoryProvider()
    context = make_context()

    asyncio.run(provider.commit(MemoryCandidate(content="apples and oranges"), context=context))

    results = asyncio.run(provider.retrieve(MemoryQuery(text="spacecraft"), context=context))

    assert results == ()


def test_commit_assigns_a_memory_id_and_preserves_metadata():
    provider = InMemoryMemoryProvider()
    context = make_context()

    result = asyncio.run(
        provider.commit(MemoryCandidate(content="x", metadata={"tag": "note"}), context=context)
    )

    assert result.memory_id
    assert result.metadata == {"tag": "note"}


def test_len_reflects_committed_count():
    provider = InMemoryMemoryProvider()
    context = make_context()
    assert len(provider) == 0

    asyncio.run(provider.commit(MemoryCandidate(content="x"), context=context))

    assert len(provider) == 1
