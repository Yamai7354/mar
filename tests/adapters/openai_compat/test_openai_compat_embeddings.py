"""Contract tests for OpenAICompatEmbeddingProvider using httpx.MockTransport."""

from __future__ import annotations

import json
import httpx
import pytest

from agent_runtime.adapters.openai_compat import OpenAICompatEmbeddingProvider
from agent_runtime.models import PromptRecord
from agent_runtime.models.embeddings import EmbeddingRequest


class RecordingPromptSink:
    def __init__(self) -> None:
        self.records: list[PromptRecord] = []

    async def log_prompt(self, record: PromptRecord) -> None:
        self.records.append(record)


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


@pytest.mark.asyncio
async def test_embed_batch_logs_to_prompt_sink():
    calls = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "object": "list",
                "data": [
                    {"object": "embedding", "index": 0, "embedding": [0.1, 0.2]},
                    {"object": "embedding", "index": 1, "embedding": [0.3, 0.4]},
                    {"object": "embedding", "index": 2, "embedding": [0.5, 0.6]},
                ],
                "model": "text-embedding-mxbai-embed-large-v1",
                "usage": {"prompt_tokens": 12, "total_tokens": 12},
            },
        )

    sink = RecordingPromptSink()
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OpenAICompatEmbeddingProvider(
        "http://127.0.0.1:1234/v1",
        model="text-embedding-mxbai-embed-large-v1",
        client=client,
        sink=sink,
    )

    req = EmbeddingRequest(
        texts=["First line", "Second line", "Third line"],
        metadata={"session_id": "sess-42", "agent_id": "char:ruoxi", "role": "embed"},
    )
    res = await provider.embed(req)
    assert res.dimensions == 2

    # Exactly one HTTP call was made
    assert len(calls) == 1
    # Exactly one prompt log record was made
    assert len(sink.records) == 1
    rec = sink.records[0]
    assert rec.role == "embed"
    assert rec.session_id == "sess-42"
    assert rec.agent_id == "char:ruoxi"
    assert rec.parameters == {"texts_count": 3}
    assert rec.output == {"dimensions": 2, "count": 3}
    assert rec.usage.extra["embedding_calls"] == 1
    assert rec.usage.extra["embedded_texts"] == 3
