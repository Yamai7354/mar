"""OpenAI-compatible chat provider for local servers (LM Studio, vLLM, etc.)."""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator
from typing import Any

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None  # type: ignore[assignment]

from agent_runtime.contracts import RunError, UsageRecord
from agent_runtime.models.contracts import (
    ModelCapabilities,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ModelResponseChunk,
)
from agent_runtime.models.metered import ProviderCallError
from agent_runtime.adapters.openai_compat.endpoint import local_endpoint


class OpenAICompatChatProvider:
    """Implements StreamingModelProvider for OpenAI-compatible HTTP servers.

    Designed for LM Studio and other local engines that provide `/v1/chat/completions`.
    Extracts token counts from the server's `usage` payload.
    """

    capabilities = ModelCapabilities(
        supports_streaming=True,
        supports_tools=True,
        supports_structured_output=True,
        metadata={"transport": "openai_compat_http"},
    )

    def __init__(
        self,
        endpoint: str,
        *,
        model: str | None = None,
        key_env: str = "APE_MODEL_API_KEY",
        timeout: float = 90.0,
        client: httpx.AsyncClient | None = None,
        allowed_endpoints: tuple[str, ...] = (),
        default_max_tokens: int | None = None,
    ) -> None:
        if httpx is None:  # pragma: no cover
            raise RuntimeError("httpx is required to use OpenAICompatChatProvider. Install with `pip install httpx`.")

        self.endpoint = local_endpoint(endpoint, allowed_endpoints=allowed_endpoints)
        self.model = model
        self.key_env = key_env
        self.timeout = timeout
        self._client = client
        self.default_max_tokens = default_max_tokens

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if key := os.environ.get(self.key_env):
            headers["Authorization"] = f"Bearer {key}"
        return headers

    def _build_payload(self, request: ModelRequest, *, stream: bool) -> dict[str, Any]:
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        model_name = request.model or self.model
        if not model_name:
            raise ValueError("No model specified on request or provider")

        payload: dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "stream": stream,
        }

        max_tokens = request.max_tokens or self.default_max_tokens
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        if request.temperature is not None:
            payload["temperature"] = request.temperature

        if request.tools:
            payload["tools"] = request.tools

        if request.response_schema:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "response", "schema": request.response_schema},
            }

        if stream:
            payload["stream_options"] = {"include_usage": True}

        return payload

    async def generate(self, request: ModelRequest) -> ModelResponse:
        client = self._client or httpx.AsyncClient(timeout=self.timeout, trust_env=False)
        should_close = self._client is None
        try:
            payload = self._build_payload(request, stream=False)
            url = f"{self.endpoint}/chat/completions"
            resp = await client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            data = resp.json()

            choices = data.get("choices", [])
            if not choices:
                raise ValueError("No choices returned from model")

            choice = choices[0]
            message = choice.get("message", {})
            content = message.get("content")
            tool_calls = message.get("tool_calls")
            finish_reason = choice.get("finish_reason")

            usage_data = data.get("usage") or {}
            usage = UsageRecord(
                model_calls=1,
                prompt_tokens=usage_data.get("prompt_tokens", 0),
                completion_tokens=usage_data.get("completion_tokens", 0),
                total_tokens=usage_data.get("total_tokens", 0),
            )

            return ModelResponse(
                content=content,
                tool_calls=tool_calls,
                finish_reason=finish_reason,
                usage=usage,
                metadata={"model": data.get("model", payload["model"])},
            )
        except Exception as exc:
            if isinstance(exc, (ValueError, ProviderCallError)):
                raise
            retryable = isinstance(exc, (httpx.TimeoutException, httpx.NetworkError, ConnectionError, TimeoutError))
            error = RunError(
                category="provider_transport" if retryable else "provider_error",
                source="model_provider",
                message=str(exc) or exc.__class__.__name__,
                retryable=retryable,
                detail=f"endpoint={self.endpoint}, exc={type(exc).__name__}",
                metadata={"endpoint": self.endpoint, "type": type(exc).__name__},
            )
            raise ProviderCallError(error) from exc
        finally:
            if should_close:
                await client.aclose()

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelResponseChunk]:
        client = self._client or httpx.AsyncClient(timeout=self.timeout, trust_env=False)
        should_close = self._client is None
        try:
            payload = self._build_payload(request, stream=True)
            url = f"{self.endpoint}/chat/completions"
            async with client.stream("POST", url, headers=self._headers(), json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line or not line.startswith("data: "):
                        continue
                    raw = line[6:].strip()
                    if raw == "[DONE]":
                        break

                    chunk_data = json.loads(raw)
                    choices = chunk_data.get("choices", [])
                    usage_data = chunk_data.get("usage")
                    usage = None
                    if usage_data:
                        usage = UsageRecord(
                            model_calls=1,
                            prompt_tokens=usage_data.get("prompt_tokens", 0),
                            completion_tokens=usage_data.get("completion_tokens", 0),
                            total_tokens=usage_data.get("total_tokens", 0),
                        )

                    if choices:
                        choice = choices[0]
                        delta = choice.get("delta", {})
                        content = delta.get("content")
                        tool_calls = delta.get("tool_calls")
                        finish_reason = choice.get("finish_reason")

                        yield ModelResponseChunk(
                            delta=content,
                            tool_call_delta=tool_calls[0] if tool_calls else None,
                            is_final=finish_reason is not None,
                            finish_reason=finish_reason,
                            usage=usage,
                        )
                    elif usage:
                        yield ModelResponseChunk(
                            is_final=True,
                            usage=usage,
                        )
        except Exception as exc:
            if isinstance(exc, (ValueError, ProviderCallError)):
                raise
            retryable = isinstance(exc, (httpx.TimeoutException, httpx.NetworkError, ConnectionError, TimeoutError))
            error = RunError(
                category="provider_transport" if retryable else "provider_error",
                source="model_provider",
                message=str(exc) or exc.__class__.__name__,
                retryable=retryable,
                detail=f"endpoint={self.endpoint}, exc={type(exc).__name__}",
                metadata={"endpoint": self.endpoint, "type": type(exc).__name__},
            )
            raise ProviderCallError(error) from exc
        finally:
            if should_close:
                await client.aclose()
