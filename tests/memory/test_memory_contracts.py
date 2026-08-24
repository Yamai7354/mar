"""Tests for MemoryQuery / MemoryResult / MemoryCandidate / MemoryEvent (AR-009)."""

from __future__ import annotations

import pytest

from agent_runtime.memory import MemoryCandidate, MemoryEvent, MemoryEventKind, MemoryQuery, MemoryResult


def test_memory_query_defaults():
    query = MemoryQuery()
    assert query.text is None
    assert query.top_k == 10
    assert query.filters == {}


def test_memory_query_top_k_must_be_positive():
    with pytest.raises(Exception):
        MemoryQuery(top_k=0)


def test_memory_result_has_a_generated_id_by_default():
    a = MemoryResult(content="x")
    b = MemoryResult(content="x")
    assert a.memory_id != b.memory_id
    assert a.memory_id.startswith("mem_")


def test_memory_result_score_defaults_to_none():
    result = MemoryResult(content="x")
    assert result.score is None


def test_memory_candidate_has_no_memory_id_field():
    candidate = MemoryCandidate(content="x", source="test")
    assert not hasattr(candidate, "memory_id")
    assert candidate.source == "test"


def test_memory_candidate_default_source_is_empty_string():
    candidate = MemoryCandidate(content="x")
    assert candidate.source == ""


def test_memory_event_holds_query_and_results():
    result = MemoryResult(content="x")
    event = MemoryEvent(kind=MemoryEventKind.RETRIEVED, query=MemoryQuery(text="x"), results=(result,))
    assert event.kind is MemoryEventKind.RETRIEVED
    assert event.results == (result,)


def test_memory_event_holds_candidate():
    candidate = MemoryCandidate(content="x")
    event = MemoryEvent(kind=MemoryEventKind.PROPOSED, candidate=candidate)
    assert event.candidate is candidate


def test_contracts_are_frozen():
    query = MemoryQuery()
    with pytest.raises(Exception):
        query.top_k = 5  # type: ignore[misc]
