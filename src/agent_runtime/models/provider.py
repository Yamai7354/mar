"""ModelProvider — the abstraction every model backend implements (AR-005).

Core runtime code depends only on this protocol, never on a vendor SDK
(OpenAI, Ollama, llama.cpp, vLLM, or any other) directly (project rule 9).
Streaming is a separate, optional protocol (``StreamingModelProvider``)
rather than a method every provider must implement, since not every backend
can stream; callers check support structurally
(``isinstance(provider, StreamingModelProvider)``) or via
``provider.capabilities.supports_streaming`` before relying on it.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol, runtime_checkable

from agent_runtime.models.contracts import ModelCapabilities, ModelRequest, ModelResponse, ModelResponseChunk


@runtime_checkable
class ModelProvider(Protocol):
    """A model backend capable of standard (non-streamed) generation."""

    @property
    def capabilities(self) -> ModelCapabilities: ...

    async def generate(self, request: ModelRequest) -> ModelResponse: ...


@runtime_checkable
class StreamingModelProvider(ModelProvider, Protocol):
    """A ``ModelProvider`` that can also stream a generation incrementally."""

    def stream(self, request: ModelRequest) -> AsyncIterator[ModelResponseChunk]: ...
