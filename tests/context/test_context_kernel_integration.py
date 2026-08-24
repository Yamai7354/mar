"""Integration: an AgentExecutor built on top of ContextPipeline, run
through a real AgentRuntime end to end — proving context assembly composes
with the kernel (AR-002) rather than only working in isolation, the same
cross-ticket pattern established by AR-004..AR-007's integration tests.
"""

from __future__ import annotations

import asyncio

from agent_runtime.context import ContextPipeline, ContextProviderRegistry, RequestInputContextProvider, StaticContextProvider, ContextFragment
from agent_runtime.contracts import RunContext, RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime, ExecutionOutcome, ResolvedAgent


class ContextAssemblingExecutor:
    """A minimal AgentExecutor that assembles context via a ContextPipeline
    and echoes the assembled fragments' content back as its output — just
    enough to prove the pipeline's output reaches a real run's result."""

    def __init__(self, pipeline: ContextPipeline, provider_names: list[str]) -> None:
        self._pipeline = pipeline
        self._provider_names = provider_names

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        fragments = await self._pipeline.assemble(self._provider_names, context=context)
        return ExecutionOutcome.ok(output=[fragment.content for fragment in fragments])


class SingleAgentResolver:
    def __init__(self, agent_id: str, executor) -> None:
        self._agent_id = agent_id
        self._executor = executor

    async def resolve(self, agent_id: str) -> ResolvedAgent:
        return ResolvedAgent(agent_id=agent_id, executor=self._executor)


def test_agent_run_output_reflects_assembled_context():
    registry = ContextProviderRegistry()
    registry.register("system", StaticContextProvider((ContextFragment(source="system", kind="system", content="be helpful", priority=0),)))
    registry.register("input", RequestInputContextProvider())
    pipeline = ContextPipeline(registry=registry)

    executor = ContextAssemblingExecutor(pipeline, ["system", "input"])
    runtime = AgentRuntime(agent_resolver=SingleAgentResolver("agent-1", executor))

    result = asyncio.run(runtime.run(RunRequest(agent_id="agent-1", input={"text": "hello"})))

    assert result.status is RunStatus.SUCCEEDED
    assert result.output == ["be helpful", {"text": "hello"}]


def test_context_pipeline_failure_becomes_a_run_execution_error():
    from context_doubles import FailingProvider

    registry = ContextProviderRegistry()
    registry.register("broken", FailingProvider(RuntimeError("context boom")))
    pipeline = ContextPipeline(registry=registry)

    executor = ContextAssemblingExecutor(pipeline, ["broken"])
    runtime = AgentRuntime(agent_resolver=SingleAgentResolver("agent-1", executor))

    result = asyncio.run(runtime.run(RunRequest(agent_id="agent-1", input={})))

    assert result.status is RunStatus.FAILED
    assert any(error.category == "execution_error" for error in result.errors)
