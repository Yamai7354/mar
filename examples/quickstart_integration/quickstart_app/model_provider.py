"""The one model provider this quickstart configures -- satisfies
``agent_runtime.models.ModelProvider``.

A consumer's real model provider would wrap a real backend; this one is
self-contained on purpose, so the whole example runs with no network
access and no API key, while still exercising a real ``generate()`` call
through a real ``ModelProvider`` implementation the consumer owns.
"""

from __future__ import annotations

from agent_runtime.contracts import UsageRecord
from agent_runtime.models import ModelCapabilities, ModelRequest, ModelResponse


class UppercaseModelProvider:
    """Deterministically upper-cases whatever text it's given -- enough to
    prove a real ``ModelProvider`` call happened without any external
    dependency."""

    @property
    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(supports_streaming=False, supports_structured_output=False, supports_tools=False)

    async def generate(self, request: ModelRequest) -> ModelResponse:
        last = request.messages[-1] if request.messages else None
        text = str(last.content) if last is not None else ""
        content = text.upper()
        return ModelResponse(
            content=content,
            usage=UsageRecord(model_calls=1, prompt_tokens=len(text.split()), completion_tokens=len(content.split())),
            finish_reason="stop",
        )
