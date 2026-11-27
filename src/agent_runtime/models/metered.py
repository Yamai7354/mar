"""Metered providers: model and embedding calls governed by the current run.

``MeteredModelProvider`` and ``MeteredEmbeddingProvider`` wrap any
``ModelProvider`` / ``EmbeddingProvider``. When a run is executing
(``current_run_control()`` is set) every call:

1. checks cancellation (and, for model calls, the run budget) **before** it
   starts -- a call the budget does not allow is never made;
2. emits ``ModelRequested``/``ModelResponded`` (or the embedding pair) with
   sizes and timings only, never prompt text;
3. records usage on the run, so ``RunResult.usage`` reflects actual calls;
4. retries transport failures (per ``RetryPolicy``) -- each attempt is a
   counted call. Semantic retries (regenerating because the *content* was
   wrong) are an application decision and never happen here.

Outside a run, the wrappers just delegate (with transport retries).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

from agent_runtime.budget import RetryPolicy
from agent_runtime.contracts import RunError, UsageRecord
from agent_runtime.events import EventType
from agent_runtime.kernel.control import RunControl, current_run_control
from agent_runtime.models.contracts import ModelCapabilities, ModelMessage, ModelRequest, ModelResponse
from agent_runtime.models.embeddings import EmbeddingProvider, EmbeddingRequest, EmbeddingResponse
from agent_runtime.models.logging import PromptRecord, PromptSink
from agent_runtime.models.provider import ModelProvider


class ProviderCallError(Exception):
    """A provider call failed. ``error.retryable`` marks transport failures that may be retried."""

    def __init__(self, error: RunError) -> None:
        super().__init__(error.message)
        self.error = error


def classify_provider_error(exc: Exception, *, source: str) -> RunError:
    """Default classification: timeouts and connection problems are retryable transport failures."""
    if isinstance(exc, ProviderCallError):
        return exc.error
    retryable = isinstance(exc, (TimeoutError, ConnectionError, asyncio.TimeoutError))
    return RunError(
        category="provider_transport" if retryable else "provider_error",
        message=str(exc) or exc.__class__.__name__,
        source=source,
        retryable=retryable,
        detail=repr(exc),
    )


async def _call_with_retries(
    *,
    name: str,
    kind: str,
    call: Callable[[], Awaitable[Any]],
    usage_of: Callable[[Any], UsageRecord],
    request_payload: dict[str, Any],
    response_payload: Callable[[Any], dict[str, Any]],
    retry_policy: RetryPolicy | None,
    classify: Callable[[Exception], RunError],
    preflight: Callable[[RunControl], None],
    failed_usage: UsageRecord,
    sleep: Callable[[float], Awaitable[None]],
) -> Any:
    requested, responded = (
        (EventType.MODEL_REQUESTED.value, EventType.MODEL_RESPONDED.value)
        if kind == "model"
        else (EventType.EMBEDDING_REQUESTED.value, EventType.EMBEDDING_RESPONDED.value)
    )
    attempt = 0
    while True:
        attempt += 1
        control = current_run_control()
        if control is not None:
            preflight(control)
            control.emit(requested, {"provider": name, "attempt": attempt, **request_payload}, source=f"{kind}_provider")
        started = time.perf_counter()
        try:
            result = await call()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - classified below
            error = classify(exc)
            elapsed = round((time.perf_counter() - started) * 1000, 2)
            if control is not None:
                control.record_usage(failed_usage)
                control.emit(
                    responded,
                    {"provider": name, "attempt": attempt, "status": "error", "category": error.category,
                     "retryable": error.retryable, "ms": elapsed},
                    source=f"{kind}_provider",
                )
            if (
                retry_policy is not None
                and retry_policy.should_retry(error, attempt=attempt)
                and (control is None or not control.should_abort())
            ):
                delay = retry_policy.next_delay_seconds(attempt)
                if control is not None:
                    control.record_retry()
                    control.emit(
                        EventType.MODEL_RETRIED.value,
                        {"provider": name, "attempt": attempt, "delay_s": delay, "category": error.category},
                        source=f"{kind}_provider",
                    )
                await sleep(delay)
                continue
            raise ProviderCallError(error) from exc
        if control is not None:
            control.record_usage(usage_of(result))
            control.emit(
                responded,
                {"provider": name, "attempt": attempt, "status": "ok",
                 "ms": round((time.perf_counter() - started) * 1000, 2), **response_payload(result)},
                source=f"{kind}_provider",
            )
        return result


class MeteredModelProvider:
    """A ``ModelProvider`` whose calls are budgeted, metered, and retried under the current run."""

    def __init__(
        self,
        inner: ModelProvider,
        *,
        name: str = "model",
        retry_policy: RetryPolicy | None = None,
        classify: Callable[[Exception], RunError] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._inner = inner
        self._name = name
        self._retry_policy = retry_policy
        self._classify = classify or (lambda exc: classify_provider_error(exc, source=f"model:{name}"))
        self._sleep = sleep

    @property
    def capabilities(self) -> ModelCapabilities:
        return self._inner.capabilities

    @property
    def inner(self) -> ModelProvider:
        return self._inner

    async def generate(self, request: ModelRequest) -> ModelResponse:
        prompt_chars = sum(len(str(m.content or "")) for m in request.messages)

        def usage_of(response: ModelResponse) -> UsageRecord:
            usage = response.usage
            if usage.model_calls == 0:
                usage = usage.model_copy(update={"model_calls": 1})
            return usage

        return await _call_with_retries(
            name=self._name,
            kind="model",
            call=lambda: self._inner.generate(request),
            usage_of=usage_of,
            request_payload={"messages": len(request.messages), "prompt_chars": prompt_chars,
                             "max_tokens": request.max_tokens, "purpose": request.metadata.get("purpose")},
            response_payload=lambda r: {"finish_reason": r.finish_reason,
                                        "completion_tokens": r.usage.completion_tokens,
                                        "prompt_tokens": r.usage.prompt_tokens,
                                        "output_chars": len(str(r.content or ""))},
            retry_policy=self._retry_policy,
            classify=self._classify,
            preflight=lambda control: control.preflight_model_call(),
            failed_usage=UsageRecord(model_calls=1),
            sleep=self._sleep,
        )


class MeteredEmbeddingProvider:
    """An ``EmbeddingProvider`` whose calls are cancellable and metered under the current run."""

    def __init__(
        self,
        inner: EmbeddingProvider,
        *,
        name: str = "embedding",
        retry_policy: RetryPolicy | None = None,
        classify: Callable[[Exception], RunError] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        sink: PromptSink | None = None,
    ) -> None:
        self._inner = inner
        self._name = name
        self._retry_policy = retry_policy
        self._classify = classify or (lambda exc: classify_provider_error(exc, source=f"embedding:{name}"))
        self._sleep = sleep
        self._sink = sink

    @property
    def inner(self) -> EmbeddingProvider:
        return self._inner

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        def usage_of(response: EmbeddingResponse) -> UsageRecord:
            extra = dict(response.usage.extra)
            extra["embedding_calls"] = extra.get("embedding_calls", 0) + 1
            extra["embedded_texts"] = extra.get("embedded_texts", 0) + len(request.texts)
            return response.usage.model_copy(update={"extra": extra})

        started = time.perf_counter()
        error_msg: str | None = None
        res: EmbeddingResponse | None = None
        try:
            res = await _call_with_retries(
                name=self._name,
                kind="embedding",
                call=lambda: self._inner.embed(request),
                usage_of=usage_of,
                request_payload={"texts": len(request.texts), "purpose": request.metadata.get("purpose")},
                response_payload=lambda r: {"dimensions": r.dimensions},
                retry_policy=self._retry_policy,
                classify=self._classify,
                preflight=lambda control: control.raise_if_cancelled(),
                failed_usage=UsageRecord(extra={"embedding_calls": 1, "embedded_texts": len(request.texts)}),
                sleep=self._sleep,
            )
            return res
        except Exception as exc:
            error_msg = str(exc) or exc.__class__.__name__
            raise
        finally:
            if self._sink is not None:
                elapsed = round((time.perf_counter() - started) * 1000, 2)
                control = current_run_control()
                ctx = getattr(control, "context", None) if control is not None else None
                run_id = (
                    ctx.run_id
                    if ctx is not None
                    else (getattr(control, "run_id", None) if control is not None else None)
                    or request.metadata.get("run_id")
                )
                session_id = ctx.session_id if ctx is not None else request.metadata.get("session_id")
                agent_id = ctx.agent_id if ctx is not None else request.metadata.get("agent_id")
                messages = [ModelMessage(role="user", content=t) for t in request.texts]
                output = {
                    "dimensions": res.dimensions if res is not None else 0,
                    "count": len(res.vectors) if res is not None else 0,
                }
                record = PromptRecord(
                    run_id=run_id,
                    session_id=session_id,
                    agent_id=agent_id,
                    role=request.metadata.get("role", "embed"),
                    model_id=res.model if res is not None else None,
                    messages=messages,
                    parameters={"texts_count": len(request.texts)},
                    output=output,
                    usage=res.usage if res is not None else UsageRecord(),
                    latency_ms=elapsed,
                    error=error_msg,
                    metadata=request.metadata,
                )
                try:
                    await self._sink.log_prompt(record)
                except Exception:
                    pass
