"""OpenAI-compatible embeddings provider for local servers (LM Studio, vLLM, etc.)."""

from __future__ import annotations

import os
from typing import Any

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None  # type: ignore[assignment]

from agent_runtime.contracts import RunError, UsageRecord
from agent_runtime.models.embeddings import (
    EmbeddingProvider,
    EmbeddingRequest,
    EmbeddingResponse,
)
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
    ) -> None:
        if httpx is None:  # pragma: no cover
            raise RuntimeError("httpx is required to use OpenAICompatEmbeddingProvider. Install with `pip install httpx`.")

        self.endpoint = local_endpoint(endpoint, allowed_endpoints=allowed_endpoints)
        self.model = model
        self.key_env = key_env
        self.timeout = timeout
        self._client = client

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

            return EmbeddingResponse(
                vectors=vectors,
                model=model_name,
                dimensions=dimensions,
                usage=usage,
                metadata={"raw_model": data.get("model", model_name)},
            )
        except Exception as exc:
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
            if should_close:
                await client.aclose()
