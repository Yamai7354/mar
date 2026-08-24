"""Tests for KGKMemoryAdapter (AR-010)."""

from __future__ import annotations

import asyncio

from agent_runtime.adapters.kgk import KGKMemoryAdapter
from agent_runtime.memory import MemoryCandidate, MemoryProvider, MemoryQuery
from kgk_doubles import FakeKGKClient, make_context


def test_adapter_satisfies_memory_provider_protocol():
    adapter = KGKMemoryAdapter(FakeKGKClient())
    assert isinstance(adapter, MemoryProvider)


def test_retrieve_translates_query_into_a_kgk_client_call():
    client = FakeKGKClient()
    adapter = KGKMemoryAdapter(client)
    context = make_context()

    results = asyncio.run(adapter.retrieve(MemoryQuery(text="hello", top_k=1, filters={"a": 1}), context=context))

    assert client.query_calls == [{"text": "hello", "top_k": 1, "filters": {"a": 1}}]
    assert len(results) == 1


def test_retrieve_translates_kgk_records_into_memory_results():
    client = FakeKGKClient()
    adapter = KGKMemoryAdapter(client)
    context = make_context()

    results = asyncio.run(adapter.retrieve(MemoryQuery(top_k=2), context=context))

    assert results[0].memory_id == "kgk-1"
    assert results[0].content == "first record"
    assert results[0].score == 0.9
    assert results[0].metadata == {"tag": "a"}
    # second record has no "metadata" key in the raw KGK record at all
    assert results[1].metadata == {}


def test_commit_translates_candidate_into_a_kgk_ingest_call():
    client = FakeKGKClient()
    adapter = KGKMemoryAdapter(client)
    context = make_context()

    result = asyncio.run(
        adapter.commit(MemoryCandidate(content="a fact", source="agent-1", metadata={"k": "v"}), context=context)
    )

    assert client.ingest_calls == [{"content": "a fact", "metadata": {"k": "v", "source": "agent-1"}}]
    assert result.memory_id == "kgk-new-1"
    assert result.content == "a fact"


def test_commit_does_not_overwrite_an_explicit_source_metadata_key():
    client = FakeKGKClient()
    adapter = KGKMemoryAdapter(client)
    context = make_context()

    asyncio.run(
        adapter.commit(
            MemoryCandidate(content="x", source="agent-1", metadata={"source": "explicit"}), context=context
        )
    )

    assert client.ingest_calls[0]["metadata"] == {"source": "explicit"}
