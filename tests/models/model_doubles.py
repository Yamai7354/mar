"""A second, independent ModelProvider implementation used only to prove
interchangeability with FakeModelProvider through the shared contract test
suite (test_model_provider_contract.py). Not shipped in the package: AR-005
only requires *a* fake provider in the package itself (FakeModelProvider);
this one exists purely to demonstrate two unrelated implementations can
pass the same contract tests.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from agent_runtime.contracts import UsageRecord
from agent_runtime.models import ModelCapabilities, ModelRequest, ModelResponse, ModelResponseChunk


class EchoUpperModelProvider:
    """Deterministically uppercases the last message's content. Shares no code with FakeModelProvider."""

    @property
    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(supports_streaming=True)

    async def generate(self, request: ModelRequest) -> ModelResponse:
        text = self._reply_for(request)
        return ModelResponse(content=text, usage=UsageRecord(model_calls=1, prompt_tokens=1, completion_tokens=1))

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelResponseChunk]:
        text = self._reply_for(request)
        yield ModelResponseChunk(delta=text, is_final=True, usage=UsageRecord(model_calls=1), finish_reason="stop")

    def _reply_for(self, request: ModelRequest) -> str:
        last = request.messages[-1] if request.messages else None
        text = last.content if last is not None else ""
        return str(text).upper()
