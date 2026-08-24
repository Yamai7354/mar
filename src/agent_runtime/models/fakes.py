"""FakeModelProvider — a deterministic, dependency-free ModelProvider (AR-005).

Satisfies the ticket's "at least one fake provider exists for testing"
acceptance criterion. Not a mock: a real, usable implementation with no
external dependencies, so tests, demos, and later reference agents (AR-017)
can exercise the ``ModelProvider``/``StreamingModelProvider`` contracts
without a real backend.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from agent_runtime.contracts import UsageRecord
from agent_runtime.models.contracts import ModelCapabilities, ModelRequest, ModelResponse, ModelResponseChunk


def _approx_tokens(text: object) -> int:
    """A word-count stand-in for real tokenization — good enough for a fake provider's usage numbers."""
    return len(str(text).split()) if text else 0


class FakeModelProvider:
    """Deterministically echoes the last message's content back as the response.

    Supports streaming: it implements ``StreamingModelProvider`` too,
    splitting its (already-known) response into naive word chunks — useful
    for exercising streaming call sites without a real backend.
    """

    def __init__(self, *, response_prefix: str = "") -> None:
        self._response_prefix = response_prefix

    @property
    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(supports_streaming=True, supports_structured_output=False, supports_tools=False)

    async def generate(self, request: ModelRequest) -> ModelResponse:
        content = self._reply_for(request)
        return ModelResponse(
            content=content,
            usage=UsageRecord(
                model_calls=1,
                prompt_tokens=sum(_approx_tokens(m.content) for m in request.messages),
                completion_tokens=_approx_tokens(content),
            ),
            finish_reason="stop",
        )

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelResponseChunk]:
        content = self._reply_for(request)
        words = content.split(" ") if content else [""]
        for index, word in enumerate(words):
            is_final = index == len(words) - 1
            yield ModelResponseChunk(
                delta=word if is_final else f"{word} ",
                is_final=is_final,
                usage=UsageRecord(model_calls=1, completion_tokens=_approx_tokens(content)) if is_final else None,
                finish_reason="stop" if is_final else None,
            )

    def _reply_for(self, request: ModelRequest) -> str:
        last = request.messages[-1] if request.messages else None
        text = last.content if last is not None else ""
        return f"{self._response_prefix}{text}"
