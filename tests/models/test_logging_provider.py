"""Tests for LoggingModelProvider and PromptSink protocol (M2)."""

from __future__ import annotations

import pytest

from agent_runtime.contracts import UsageRecord
from agent_runtime.models import (
    FakeModelProvider,
    LoggingModelProvider,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    PromptRecord,
    PromptSink,
)


class InMemoryPromptSink:
    def __init__(self) -> None:
        self.records: list[PromptRecord] = []

    async def log_prompt(self, record: PromptRecord) -> None:
        self.records.append(record)


@pytest.mark.asyncio
async def test_logging_provider_records_successful_call():
    sink = InMemoryPromptSink()
    fake = FakeModelProvider(response_prefix="Echo: ")
    provider = LoggingModelProvider(fake, sink, role="voice", model_id="gemma-4-12b")

    req = ModelRequest(
        messages=[ModelMessage(role="user", content="Hello back")],
        metadata={"session_id": "sess-1", "agent_id": "char:ruoxi"},
        temperature=0.7,
        max_tokens=256,
    )
    res = await provider.generate(req)

    assert res.content == "Echo: Hello back"
    assert len(sink.records) == 1
    rec = sink.records[0]
    assert rec.role == "voice"
    assert rec.model_id == "gemma-4-12b"
    assert rec.session_id == "sess-1"
    assert rec.agent_id == "char:ruoxi"
    assert rec.output == "Echo: Hello back"
    assert rec.usage.total_tokens > 0
    assert rec.parameters == {"temperature": 0.7, "max_tokens": 256}
    assert rec.latency_ms >= 0
    assert rec.error is None


@pytest.mark.asyncio
async def test_logging_provider_records_failed_call():
    sink = InMemoryPromptSink()

    class FailingProvider:
        capabilities = FakeModelProvider().capabilities

        async def generate(self, request: ModelRequest) -> ModelResponse:
            raise RuntimeError("Backend down")

    provider = LoggingModelProvider(FailingProvider(), sink, role="decide", model_id="kev-4b")

    req = ModelRequest(
        messages=[ModelMessage(role="user", content="Decide this")],
        metadata={"session_id": "sess-2"},
    )

    with pytest.raises(RuntimeError, match="Backend down"):
        await provider.generate(req)

    assert len(sink.records) == 1
    rec = sink.records[0]
    assert rec.role == "decide"
    assert rec.model_id == "kev-4b"
    assert rec.session_id == "sess-2"
    assert rec.output is None
    assert rec.error == "Backend down"
    assert rec.latency_ms >= 0


@pytest.mark.asyncio
async def test_logging_provider_streaming():
    sink = InMemoryPromptSink()
    fake = FakeModelProvider(response_prefix="Stream: ")
    provider = LoggingModelProvider(fake, sink, role="voice", model_id="gemma-4-12b")

    req = ModelRequest(messages=[ModelMessage(role="user", content="hello world")])
    chunks = [c.delta async for c in provider.stream(req)]

    assert len(chunks) > 0
    assert len(sink.records) == 1
    rec = sink.records[0]
    assert rec.output == "".join(chunks)
    assert rec.error is None
