"""Embedding contracts and the ``EmbeddingProvider`` protocol.

Vendor-neutral like the chat-model contracts: a provider adapter translates
to and from these at its own boundary. Usage is reported with the common
``UsageRecord``; embedding-specific counters live in ``usage.extra``
(``embedding_calls``, ``embedded_texts``).
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import UsageRecord


class EmbeddingRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    texts: list[str] = Field(default_factory=list)
    model: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EmbeddingResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    vectors: list[list[float]] = Field(default_factory=list)
    model: str | None = None
    dimensions: int = 0
    usage: UsageRecord = Field(default_factory=UsageRecord)
    metadata: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class EmbeddingProvider(Protocol):
    """A backend that turns texts into vectors."""

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse: ...
