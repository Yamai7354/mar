"""Contract tests any ModelProvider implementation should satisfy.

Run against two independently-implemented providers — FakeModelProvider
(shipped in the package) and EchoUpperModelProvider (defined only for this
test, sharing no code with FakeModelProvider) — to prove they're
interchangeable purely through the ModelProvider/StreamingModelProvider
protocols. This is AR-005's "two interchangeable provider implementations
can pass the same contract tests" acceptance criterion.
"""

import pytest

from agent_runtime.contracts import UsageRecord
from agent_runtime.models import (
    FakeModelProvider,
    ModelCapabilities,
    ModelMessage,
    ModelProvider,
    ModelRequest,
    ModelResponse,
    StreamingModelProvider,
)

from model_doubles import EchoUpperModelProvider


@pytest.fixture(params=[FakeModelProvider, EchoUpperModelProvider], ids=["FakeModelProvider", "EchoUpperModelProvider"])
def provider(request):
    return request.param()


def test_provider_satisfies_the_model_provider_protocol(provider):
    assert isinstance(provider, ModelProvider)


def test_capabilities_is_a_model_capabilities_instance(provider):
    assert isinstance(provider.capabilities, ModelCapabilities)


async def test_generate_returns_a_model_response_carrying_usage(provider):
    request = ModelRequest(messages=[ModelMessage(role="user", content="hello")])

    response = await provider.generate(request)

    assert isinstance(response, ModelResponse)
    assert isinstance(response.usage, UsageRecord)
    assert response.usage.model_calls >= 1


async def test_generate_is_deterministic_for_the_same_request(provider):
    request = ModelRequest(messages=[ModelMessage(role="user", content="hello")])

    first = await provider.generate(request)
    second = await provider.generate(request)

    assert first.content == second.content


async def test_streaming_providers_yield_exactly_one_final_chunk_with_usage(provider):
    if not provider.capabilities.supports_streaming:
        pytest.skip(f"{provider.__class__.__name__} does not support streaming")
    assert isinstance(provider, StreamingModelProvider)

    request = ModelRequest(messages=[ModelMessage(role="user", content="hello there")])
    chunks = [chunk async for chunk in provider.stream(request)]

    assert chunks, "expected at least one chunk"
    assert chunks[-1].is_final is True
    assert chunks[-1].usage is not None
    assert all(not chunk.is_final for chunk in chunks[:-1])
