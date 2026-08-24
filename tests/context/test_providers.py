"""Tests for the built-in ContextProvider implementations (AR-008)."""

from __future__ import annotations

import asyncio

from agent_runtime.context import ContextFragment, RequestInputContextProvider, StaticContextProvider
from context_doubles import make_context


def test_static_context_provider_always_returns_the_same_fragments():
    fragments = (ContextFragment(source="system", kind="system", content="be helpful"),)
    provider = StaticContextProvider(fragments)

    result = asyncio.run(provider.provide(context=make_context()))

    assert result == fragments


def test_static_context_provider_ignores_context():
    fragments = (ContextFragment(source="system", kind="system", content="be helpful"),)
    provider = StaticContextProvider(fragments)

    result_a = asyncio.run(provider.provide(context=make_context(agent_id="agent-a")))
    result_b = asyncio.run(provider.provide(context=make_context(agent_id="agent-b")))

    assert result_a == result_b


def test_request_input_context_provider_wraps_request_input():
    provider = RequestInputContextProvider()

    result = asyncio.run(provider.provide(context=make_context(input={"text": "hello"})))

    assert len(result) == 1
    fragment = result[0]
    assert fragment.kind == "conversation"
    assert fragment.content == {"text": "hello"}
    assert fragment.source == "request_input"


def test_request_input_context_provider_custom_source():
    provider = RequestInputContextProvider(source="custom-source")

    result = asyncio.run(provider.provide(context=make_context(input="hi")))

    assert result[0].source == "custom-source"
