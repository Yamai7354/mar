"""Tests for InMemoryStateProvider (AR-011)."""

from __future__ import annotations

import asyncio

from agent_runtime.state import InMemoryStateProvider
from state_doubles import make_context


def test_set_then_get():
    provider = InMemoryStateProvider()
    context = make_context()

    asyncio.run(provider.set("mood", "curious", context=context))
    value = asyncio.run(provider.get("mood", context=context))

    assert value == "curious"


def test_missing_key_returns_none():
    provider = InMemoryStateProvider()
    context = make_context()

    assert asyncio.run(provider.get("missing", context=context)) is None


def test_scoped_by_session_id_shared_across_runs():
    provider = InMemoryStateProvider()
    run_one = make_context(run_id="run-1", session_id="session-a")
    run_two = make_context(run_id="run-2", session_id="session-a")

    asyncio.run(provider.set("trust", 5, context=run_one))

    assert asyncio.run(provider.get("trust", context=run_two)) == 5


def test_different_sessions_are_isolated():
    provider = InMemoryStateProvider()
    session_a = make_context(session_id="session-a")
    session_b = make_context(session_id="session-b")

    asyncio.run(provider.set("trust", 5, context=session_a))

    assert asyncio.run(provider.get("trust", context=session_b)) is None


def test_falls_back_to_run_id_when_no_session_id():
    provider = InMemoryStateProvider()
    run_one = make_context(run_id="run-1", session_id=None)
    run_two = make_context(run_id="run-2", session_id=None)

    asyncio.run(provider.set("trust", 5, context=run_one))

    # different runs, neither with a session_id, must not share state
    assert asyncio.run(provider.get("trust", context=run_two)) is None
    assert asyncio.run(provider.get("trust", context=run_one)) == 5
