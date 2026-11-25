"""Contract tests for OpenAICompatEmbeddingProvider using httpx.MockTransport."""

from __future__ import annotations

import json
import httpx
import pytest

from agent_runtime.adapters.openai_compat import OpenAICompatEmbeddingProvider
from agent_runtime.models.embeddings import EmbeddingRequest
from agent_runtime.models.metered import ProviderCallError


@pytest.mark.asyncio
async def test_embed_batch_contract():
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/embeddings"
        payload = json.loads(request.content)
        assert payload["model"] == "text-embedding-nomic"
        assert payload["input"] == ["first text", "second text"]

        return httpx.Response(
            200,
            json={
                "object": "list",
                "data": [
                    {"object": "embedding", "index": 0, "embedding": [0.1, 0.2, 0.3]},
                    {"object": "embedding", "index": 1, "embedding": [0.4, 0.5, 0.6]},
                ],
                "model": "text-embedding-nomic",
                "usage": {
                    "prompt_tokens": 8,
                    "total_tokens": 8,
                },
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenAICompatEmbeddingProvider("http://127.0.0.1:1234/v1", model="text-embedding-nomic", client=client)

    req = EmbeddingRequest(texts=["first text", "second text"])
    res = await provider.embed(req)

    assert len(res.vectors) == 2
    assert res.dimensions == 3
    assert res.vectors[0] == [0.1, 0.2, 0.3]
    assert res.vectors[1] == [0.4, 0.5, 0.6]
    assert res.usage.prompt_tokens == 8
    assert res.usage.extra["embedding_calls"] == 1
    assert res.usage.extra["embedded_texts"] == 2


@pytest.mark.asyncio
async def test_embed_empty_batch():
    provider = OpenAICompatEmbeddingProvider("http://127.0.0.1:1234/v1", model="test-model")
    res = await provider.embed(EmbeddingRequest(texts=[]))
    assert res.vectors == []
    assert res.dimensions == 0
    assert res.usage.extra["embedded_texts"] == 0
