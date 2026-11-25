"""MeteredModelProvider / MeteredEmbeddingProvider under a running run."""

from __future__ import annotations

import pytest

from agent_runtime.budget import RetryPolicy
from agent_runtime.contracts import RunContext, RunError, RunRequest, RunStatus, UsageRecord
from agent_runtime.kernel import AgentRuntime, BudgetExceededError, ExecutionOutcome, InMemoryEventPublisher
from agent_runtime.models import (
    EmbeddingRequest,
    EmbeddingResponse,
    MeteredEmbeddingProvider,
    MeteredModelProvider,
    ModelCapabilities,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ProviderCallError,
)


class FlakyModel:
    def __init__(self, failures: list[Exception]):
        self.failures = list(failures)
        self.calls = 0

    @property
    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities()

    async def generate(self, request: ModelRequest) -> ModelResponse:
        self.calls += 1
        if self.failures:
            raise self.failures.pop(0)
        return ModelResponse(content="hi", usage=UsageRecord(prompt_tokens=10, completion_tokens=5))


class Embedder:
    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        return EmbeddingResponse(vectors=[[0.0, 1.0] for _ in request.texts], dimensions=2)


class Resolver:
    def __init__(self, executor):
        self.executor = executor

    async def resolve(self, agent_id):
        from agent_runtime.kernel import ResolvedAgent

        return ResolvedAgent(agent_id=agent_id, executor=self.executor)


class CallsModel:
    def __init__(self, provider, times=1, embedder=None):
        self.provider = provider
        self.times = times
        self.embedder = embedder

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        for _ in range(self.times):
            await self.provider.generate(ModelRequest(messages=[ModelMessage(role="user", content="x")]))
        if self.embedder is not None:
            await self.embedder.embed(EmbeddingRequest(texts=["a", "b"]))
        return ExecutionOutcome.ok()


async def no_sleep(_delay):
    return None


async def test_usage_is_recorded_on_the_run():
    model = MeteredModelProvider(FlakyModel([]), name="m")
    embedder = MeteredEmbeddingProvider(Embedder(), name="e")
    publisher = InMemoryEventPublisher()
    runtime = AgentRuntime(agent_resolver=Resolver(CallsModel(model, times=2, embedder=embedder)),
                           event_publisher=publisher)
    result = await runtime.run(RunRequest(agent_id="a"))
    assert result.status is RunStatus.SUCCEEDED
    assert result.usage.model_calls == 2
    assert result.usage.total_tokens == 30
    assert result.usage.extra["embedding_calls"] == 1
    assert result.usage.extra["embedded_texts"] == 2
    types = [e.event_type for e in publisher.events]
    assert types.count("ModelRequested") == 2 and types.count("EmbeddingResponded") == 1


async def test_a_call_the_budget_does_not_allow_is_never_made():
    inner = FlakyModel([])
    model = MeteredModelProvider(inner)
    runtime = AgentRuntime(agent_resolver=Resolver(CallsModel(model, times=3)))
    result = await runtime.run(RunRequest(agent_id="a", constraints={"max_model_calls": 2}))
    assert result.status is RunStatus.FAILED
    assert result.errors[0].category == "budget_exceeded"
    assert inner.calls == 2


async def test_transport_failures_are_retried_and_each_attempt_counts():
    inner = FlakyModel([ConnectionError("reset")])
    model = MeteredModelProvider(inner, retry_policy=RetryPolicy(max_attempts=3), sleep=no_sleep)
    runtime = AgentRuntime(agent_resolver=Resolver(CallsModel(model)))
    result = await runtime.run(RunRequest(agent_id="a"))
    assert result.status is RunStatus.SUCCEEDED
    assert inner.calls == 2
    assert result.usage.model_calls == 2


async def test_non_transport_failures_are_not_retried():
    inner = FlakyModel([ValueError("bad request")])
    model = MeteredModelProvider(inner, retry_policy=RetryPolicy(max_attempts=3), sleep=no_sleep)
    with pytest.raises(ProviderCallError) as info:
        await model.generate(ModelRequest())
    assert info.value.error.retryable is False
    assert inner.calls == 1


async def test_provider_supplied_classification_is_respected():
    retryable = ProviderCallError(RunError(category="http_503", message="busy", source="x", retryable=True))
    inner = FlakyModel([retryable, retryable])
    model = MeteredModelProvider(inner, retry_policy=RetryPolicy(max_attempts=2), sleep=no_sleep)
    with pytest.raises(ProviderCallError):
        await model.generate(ModelRequest())
    assert inner.calls == 2


def test_budget_error_type_is_exported():
    assert issubclass(BudgetExceededError, Exception)
