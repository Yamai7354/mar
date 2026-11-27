"""LoggingModelProvider and PromptSink protocol for full prompt/response auditing (M2)."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import UsageRecord
from agent_runtime.kernel.control import current_run_control
from agent_runtime.models.contracts import (
    ModelCapabilities,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ModelResponseChunk,
)
from agent_runtime.models.embeddings import (
    EmbeddingProvider,
    EmbeddingRequest,
    EmbeddingResponse,
)
from agent_runtime.models.provider import ModelProvider, StreamingModelProvider


class PromptRecord(BaseModel):
    """The full audit record of a model call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str | None = None
    session_id: str | None = None
    agent_id: str | None = None
    role: str = Field(default="model", description="Logical role or purpose of the call, e.g. 'voice', 'decide'.")
    model_id: str | None = None
    messages: list[ModelMessage] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    output: Any = None
    usage: UsageRecord = Field(default_factory=UsageRecord)
    latency_ms: float = 0.0
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class PromptSink(Protocol):
    """Destination protocol for logged model requests and responses."""

    async def log_prompt(self, record: PromptRecord) -> None: ...


class LoggingModelProvider:
    """Wraps a ModelProvider or StreamingModelProvider to log every call to a PromptSink."""

    def __init__(
        self,
        inner: ModelProvider,
        sink: PromptSink,
        *,
        role: str = "model",
        model_id: str | None = None,
    ) -> None:
        self._inner = inner
        self._sink = sink
        self._role = role
        self._model_id = model_id

    @property
    def capabilities(self) -> ModelCapabilities:
        return self._inner.capabilities

    def _extract_context(self, request: ModelRequest) -> tuple[str | None, str | None, str | None]:
        control = current_run_control()
        if control is not None:
            ctx = getattr(control, "context", None)
            if ctx is not None:
                return ctx.run_id, ctx.session_id, ctx.agent_id
            return (
                getattr(control, "run_id", None) or request.metadata.get("run_id"),
                request.metadata.get("session_id"),
                request.metadata.get("agent_id"),
            )
        run_id = request.metadata.get("run_id")
        session_id = request.metadata.get("session_id")
        agent_id = request.metadata.get("agent_id")
        return run_id, session_id, agent_id

    def _extract_parameters(self, request: ModelRequest) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if request.max_tokens is not None:
            params["max_tokens"] = request.max_tokens
        if request.temperature is not None:
            params["temperature"] = request.temperature
        if request.tools is not None:
            params["tools"] = request.tools
        if request.response_schema is not None:
            params["response_schema"] = request.response_schema
        return params

    async def generate(self, request: ModelRequest) -> ModelResponse:
        run_id, session_id, agent_id = self._extract_context(request)
        model_id = request.model or self._model_id
        role = request.metadata.get("role", self._role)
        params = self._extract_parameters(request)

        started = time.perf_counter()
        error_msg: str | None = None
        response: ModelResponse | None = None
        try:
            response = await self._inner.generate(request)
            return response
        except Exception as exc:
            error_msg = str(exc) or exc.__class__.__name__
            raise
        finally:
            elapsed = round((time.perf_counter() - started) * 1000, 2)
            usage = response.usage if response is not None else UsageRecord()
            output = response.content if response is not None else None
            record = PromptRecord(
                run_id=run_id,
                session_id=session_id,
                agent_id=agent_id,
                role=role,
                model_id=model_id,
                messages=request.messages,
                parameters=params,
                output=output,
                usage=usage,
                latency_ms=elapsed,
                error=error_msg,
                metadata=request.metadata,
            )
            try:
                await self._sink.log_prompt(record)
            except Exception:
                pass

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelResponseChunk]:
        if not isinstance(self._inner, StreamingModelProvider):
            raise TypeError(f"Inner provider {type(self._inner).__name__} does not implement StreamingModelProvider")

        run_id, session_id, agent_id = self._extract_context(request)
        model_id = request.model or self._model_id
        role = request.metadata.get("role", self._role)
        params = self._extract_parameters(request)

        started = time.perf_counter()
        error_msg: str | None = None
        collected_deltas: list[str] = []
        final_usage: UsageRecord = UsageRecord()

        try:
            async for chunk in self._inner.stream(request):
                if chunk.delta and isinstance(chunk.delta, str):
                    collected_deltas.append(chunk.delta)
                if chunk.usage:
                    final_usage = chunk.usage
                yield chunk
        except Exception as exc:
            error_msg = str(exc) or exc.__class__.__name__
            raise
        finally:
            elapsed = round((time.perf_counter() - started) * 1000, 2)
            output = "".join(collected_deltas) if collected_deltas else None
            record = PromptRecord(
                run_id=run_id,
                session_id=session_id,
                agent_id=agent_id,
                role=role,
                model_id=model_id,
                messages=request.messages,
                parameters=params,
                output=output,
                usage=final_usage,
                latency_ms=elapsed,
                error=error_msg,
                metadata=request.metadata,
            )
            try:
                await self._sink.log_prompt(record)
            except Exception:
                pass


class LoggingEmbeddingProvider:
    """Wraps an EmbeddingProvider to log every batch embedding call to a PromptSink (M2/M3)."""

    def __init__(
        self,
        inner: EmbeddingProvider,
        sink: PromptSink,
        *,
        role: str = "embed",
        model_id: str | None = None,
    ) -> None:
        self._inner = inner
        self._sink = sink
        self._role = role
        self._model_id = model_id

    @property
    def inner(self) -> EmbeddingProvider:
        return self._inner

    def _extract_context(self, request: EmbeddingRequest) -> tuple[str | None, str | None, str | None]:
        control = current_run_control()
        if control is not None:
            ctx = getattr(control, "context", None)
            if ctx is not None:
                return ctx.run_id, ctx.session_id, ctx.agent_id
            return (
                getattr(control, "run_id", None) or request.metadata.get("run_id"),
                request.metadata.get("session_id"),
                request.metadata.get("agent_id"),
            )
        run_id = request.metadata.get("run_id")
        session_id = request.metadata.get("session_id")
        agent_id = request.metadata.get("agent_id")
        return run_id, session_id, agent_id

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        run_id, session_id, agent_id = self._extract_context(request)
        model_id = request.model or self._model_id
        role = request.metadata.get("role", self._role)

        started = time.perf_counter()
        error_msg: str | None = None
        response: EmbeddingResponse | None = None
        try:
            response = await self._inner.embed(request)
            return response
        except Exception as exc:
            error_msg = str(exc) or exc.__class__.__name__
            raise
        finally:
            elapsed = round((time.perf_counter() - started) * 1000, 2)
            usage = response.usage if response is not None else UsageRecord()
            output = {
                "dimensions": response.dimensions if response is not None else 0,
                "count": len(response.vectors) if response is not None else 0,
            }
            messages = [ModelMessage(role="user", content=t) for t in request.texts]
            record = PromptRecord(
                run_id=run_id,
                session_id=session_id,
                agent_id=agent_id,
                role=role,
                model_id=model_id,
                messages=messages,
                parameters={"texts_count": len(request.texts)},
                output=output,
                usage=usage,
                latency_ms=elapsed,
                error=error_msg,
                metadata=request.metadata,
            )
            try:
                await self._sink.log_prompt(record)
            except Exception:
                pass

