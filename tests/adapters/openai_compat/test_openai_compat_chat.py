"""Contract tests for OpenAICompatChatProvider using httpx.MockTransport."""

from __future__ import annotations

import json
import httpx
import pytest

from agent_runtime.adapters.openai_compat import OpenAICompatChatProvider, local_endpoint
from agent_runtime.models.contracts import ModelMessage, ModelRequest
from agent_runtime.models.metered import ProviderCallError


def test_local_endpoint_enforces_loopback():
    assert local_endpoint("http://127.0.0.1:1234/v1") == "http://127.0.0.1:1234/v1"
    assert local_endpoint("http://localhost:1234/v1/") == "http://localhost:1234/v1"

    with pytest.raises(ValueError, match="loopback"):
        local_endpoint("https://api.openai.com/v1")

    with pytest.raises(ValueError, match="loopback"):
        local_endpoint("http://user:pass@127.0.0.1:1234/v1")

    # Allowed endpoint override
    assert local_endpoint("http://192.168.1.50:1234/v1", allowed_endpoints=("http://192.168.1.50:1234/v1",)) == "http://192.168.1.50:1234/v1"


@pytest.mark.asyncio
async def test_generate_contract():
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        payload = json.loads(request.content)
        assert payload["model"] == "gemma-4-12b"
        assert payload["messages"] == [{"role": "user", "content": "Hello"}]
        assert payload["stream"] is False

        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "model": "gemma-4-12b",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "Hey there!"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 12,
                    "completion_tokens": 4,
                    "total_tokens": 16,
                },
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenAICompatChatProvider("http://127.0.0.1:1234/v1", model="gemma-4-12b", client=client)

    req = ModelRequest(messages=[ModelMessage(role="user", content="Hello")])
    res = await provider.generate(req)

    assert res.content == "Hey there!"
    assert res.finish_reason == "stop"
    assert res.usage.prompt_tokens == 12
    assert res.usage.completion_tokens == 4
    assert res.usage.total_tokens == 16


@pytest.mark.asyncio
async def test_stream_contract():
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        payload = json.loads(request.content)
        assert payload["stream"] is True

        sse_body = (
            b'data: {"choices":[{"index":0,"delta":{"content":"Hey"},"finish_reason":null}]}\n\n'
            b'data: {"choices":[{"index":0,"delta":{"content":" stranger"},"finish_reason":null}]}\n\n'
            b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":10,"completion_tokens":2,"total_tokens":12}}\n\n'
            b'data: [DONE]\n\n'
        )
        return httpx.Response(200, content=sse_body, headers={"content-type": "text/event-stream"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenAICompatChatProvider("http://127.0.0.1:1234/v1", model="gemma-4-12b", client=client)

    req = ModelRequest(messages=[ModelMessage(role="user", content="Hey")])
    chunks = [c async for c in provider.stream(req)]

    assert len(chunks) == 3
    assert chunks[0].delta == "Hey"
    assert chunks[1].delta == " stranger"
    assert chunks[2].is_final is True
    assert chunks[2].finish_reason == "stop"
    assert chunks[2].usage is not None
    assert chunks[2].usage.total_tokens == 12


@pytest.mark.asyncio
async def test_error_handling_wraps_in_provider_call_error():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "Internal server error"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenAICompatChatProvider("http://127.0.0.1:1234/v1", model="gemma-4-12b", client=client)

    req = ModelRequest(messages=[ModelMessage(role="user", content="Test")])
    with pytest.raises(ProviderCallError):
        await provider.generate(req)
