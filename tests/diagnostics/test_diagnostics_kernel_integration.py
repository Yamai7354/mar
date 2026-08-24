"""Integration: reconstructing a real, multi-subsystem run (with a child run)
purely from a shared InMemoryEventPublisher's events (AR-015).

Drives a real AgentRuntime through ContextPipeline, ToolBus, and
ChildRunDelegator (AR-008/AR-006/AR-014) -- exactly the acceptance criteria
this ticket claims: the run can be reconstructed from its event history,
component timings are identifiable, policy decisions appear in the trace,
and child runs appear hierarchically -- with no diagnostics-specific
instrumentation added to any of those subsystems.
"""

from __future__ import annotations

from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.context import ContextPipeline, ContextProviderRegistry, StaticContextProvider
from agent_runtime.delegation import ChildRunDelegator
from agent_runtime.diagnostics import build_run_trace, render_text
from agent_runtime.kernel import AgentRuntime, ExecutionOutcome, InMemoryEventPublisher, ResolvedAgent
from agent_runtime.tools import Tool, ToolBus, ToolCall, ToolRegistry


async def _echo(arguments, context):
    return arguments


class ChildExecutor:
    """Assembles context, then calls a tool -- so the child run's own trace
    has real spans of its own, not just a bare RunStarted/RunCompleted."""

    def __init__(self, *, context_pipeline: ContextPipeline, tool_bus: ToolBus) -> None:
        self._context_pipeline = context_pipeline
        self._tool_bus = tool_bus

    async def execute(self, context) -> ExecutionOutcome:
        await self._context_pipeline.assemble(["static"], context=context)
        result = await self._tool_bus.invoke(ToolCall(tool_name="echo", arguments={"x": 1}), context=context)
        return ExecutionOutcome.ok(output=result.output)


class ParentExecutor:
    def __init__(self, delegator: ChildRunDelegator) -> None:
        self._delegator = delegator

    async def execute(self, context) -> ExecutionOutcome:
        outcome = await self._delegator.run_child(context, agent_id="child-agent")
        return ExecutionOutcome.ok(output=outcome.result.output)


class Resolver:
    def __init__(self, executors: dict) -> None:
        self._executors = executors

    async def resolve(self, agent_id):
        return ResolvedAgent(agent_id=agent_id, executor=self._executors[agent_id])


async def test_reconstructs_a_real_multi_subsystem_run_with_a_child():
    events = InMemoryEventPublisher()

    context_registry = ContextProviderRegistry()
    context_registry.register("static", StaticContextProvider(fragments=()))
    context_pipeline = ContextPipeline(registry=context_registry, event_publisher=events)

    tool_registry = ToolRegistry()
    tool_registry.register(Tool(name="echo", handler=_echo))
    tool_bus = ToolBus(registry=tool_registry, event_publisher=events)

    executors: dict[str, object] = {"child-agent": ChildExecutor(context_pipeline=context_pipeline, tool_bus=tool_bus)}
    resolver = Resolver(executors)
    runtime = AgentRuntime(agent_resolver=resolver, event_publisher=events)
    delegator = ChildRunDelegator(runtime=runtime)
    executors["parent-agent"] = ParentExecutor(delegator)

    top_request = RunRequest(run_id="top-run", agent_id="parent-agent", input={})
    result = await runtime.run(top_request)
    assert result.status is RunStatus.SUCCEEDED

    trace = build_run_trace(events.events, root_run_id="top-run")

    # A run can be reconstructed from its event history:
    assert trace.status == "succeeded"
    assert trace.run_id == "top-run"

    # Policy decisions appear in the run trace (kernel's pre/post-run checkpoints):
    stages = {d.stage for d in trace.policy_decisions}
    assert {"pre_run", "post_run"} <= stages

    # Child runs appear hierarchically:
    assert len(trace.children) == 1
    child_trace = trace.children[0]
    assert child_trace.status == "succeeded"

    # Diagnostics can identify component timings -- on the CHILD's own trace,
    # since that's where the context assembly and tool call actually happened:
    child_components = {span.component for span in child_trace.spans}
    assert "context_assembly" in child_components
    assert "tool_call" in child_components
    tool_span = next(s for s in child_trace.spans if s.component == "tool_call")
    assert tool_span.metadata["tool_name"] == "echo"
    assert tool_span.duration_seconds is not None

    # And the whole thing renders as a readable tree with no extra plumbing:
    text = render_text(trace)
    assert "RUN top-run" in text
    assert "RUN " + child_trace.run_id in text
    assert "tool_call: echo" in text
