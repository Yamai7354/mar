"""OpenAI-compatible embeddings provider for local servers (LM Studio, vLLM, etc.)."""

from __future__ import annotations

import os
import time

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None  # type: ignore[assignment]

from agent_runtime.contracts import RunError, UsageRecord
from agent_runtime.kernel.control import current_run_control
from agent_runtime.models.contracts import ModelMessage
from agent_runtime.models.embeddings import (
    EmbeddingRequest,
    EmbeddingResponse,
)
from agent_runtime.models.logging import PromptRecord, PromptSink
from agent_runtime.models.metered import ProviderCallError
from agent_runtime.adapters.openai_compat.endpoint import local_endpoint


class OpenAICompatEmbeddingProvider:
    """Implements EmbeddingProvider for OpenAI-compatible HTTP servers.

    Designed for LM Studio and other local engines providing `/v1/embeddings`.
    Sends requests in batches and extracts vectors and usage.
    """

    def __init__(
        self,
        endpoint: str,
        *,
        model: str | None = None,
        key_env: str = "APE_MODEL_API_KEY",
        timeout: float = 60.0,
        client: httpx.AsyncClient | None = None,
        allowed_endpoints: tuple[str, ...] = (),
        sink: PromptSink | None = None,
    ) -> None:
        if httpx is None:  # pragma: no cover
            raise RuntimeError("httpx is required to use OpenAICompatEmbeddingProvider. Install with `pip install httpx`.")

        self.endpoint = local_endpoint(endpoint, allowed_endpoints=allowed_endpoints)
        self.model = model
        self.key_env = key_env
        self.timeout = timeout
        self._client = client
        self.sink = sink

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if key := os.environ.get(self.key_env):
            headers["Authorization"] = f"Bearer {key}"
        return headers

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        model_name = request.model or self.model
        if not model_name:
            raise ValueError("No model specified on request or provider")

        if not request.texts:
            return EmbeddingResponse(
                vectors=[],
                model=model_name,
                dimensions=0,
                usage=UsageRecord(extra={"embedding_calls": 0, "embedded_texts": 0}),
            )

        client = self._client or httpx.AsyncClient(timeout=self.timeout, trust_env=False)
        should_close = self._client is None
        started = time.perf_counter()
        error_msg: str | None = None
        result_response: EmbeddingResponse | None = None
        try:
            payload = {
                "model": model_name,
                "input": request.texts,
            }
            url = f"{self.endpoint}/embeddings"
            resp = await client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            data = resp.json()

            items = sorted(data.get("data", []), key=lambda x: x.get("index", 0))
            vectors = [item["embedding"] for item in items]
            dimensions = len(vectors[0]) if vectors else 0

            usage_data = data.get("usage") or {}
            usage = UsageRecord(
                prompt_tokens=usage_data.get("prompt_tokens", 0),
                total_tokens=usage_data.get("total_tokens", 0),
                extra={
                    "embedding_calls": 1,
                    "embedded_texts": len(request.texts),
                },
            )

            result_response = EmbeddingResponse(
                vectors=vectors,
                model=model_name,
                dimensions=dimensions,
                usage=usage,
                metadata={"raw_model": data.get("model", model_name)},
            )
            return result_response
        except Exception as exc:
            error_msg = str(exc) or exc.__class__.__name__
            if isinstance(exc, (ValueError, ProviderCallError)):
                raise
            retryable = isinstance(exc, (httpx.TimeoutException, httpx.NetworkError, ConnectionError, TimeoutError))
            error = RunError(
                category="provider_transport" if retryable else "provider_error",
                source="embedding_provider",
                message=str(exc) or exc.__class__.__name__,
                retryable=retryable,
                detail=f"endpoint={self.endpoint}, exc={type(exc).__name__}",
                metadata={"endpoint": self.endpoint, "type": type(exc).__name__},
            )
            raise ProviderCallError(error) from exc
        finally:
            if self.sink is not None:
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
                    "dimensions": result_response.dimensions if result_response is not None else 0,
                    "count": len(result_response.vectors) if result_response is not None else 0,
                }
                record = PromptRecord(
                    run_id=run_id,
                    session_id=session_id,
                    agent_id=agent_id,
                    role=request.metadata.get("role", "embed"),
                    model_id=result_response.model if result_response is not None else model_name,
                    messages=messages,
                    parameters={"texts_count": len(request.texts)},
                    output=output,
                    usage=result_response.usage if result_response is not None else UsageRecord(),
                    latency_ms=elapsed,
                    error=error_msg,
                    metadata=request.metadata,
                )
                try:
                    await self.sink.log_prompt(record)
                except Exception:
                    pass
            if should_close:
                await client.aclose()
