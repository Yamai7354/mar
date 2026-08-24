"""Cross-cutting integration tests for AR-017's acceptance criteria that no
single agent's test file can prove alone:

* "All reference agents use the same runtime" -- one ``AgentRuntime``
  instance below serves Echo, Tool, and Memory agents together.
* "No reference agent requires runtime modification" -- nothing here (or
  in ``agent_runtime.reference_agents``) imports or touches
  ``agent_runtime.kernel.runtime``'s internals; every agent is driven
  entirely through the kernel's existing public ``run``/``stream`` API.
* "Integration tests exercise full run lifecycle" -- each run below is
  reconstructed via AR-015's ``build_run_trace`` from the real event
  stream, proving the lifecycle (start -> work -> completion, with nested
  component spans) is genuinely observable end to end, not just that a
  final status came back.
* "Each agent can be defined primarily through configuration/composition"
  -- every agent registered below is built by one ``make_*_agent(...)``
  call, configured with which model/tool bus/memory gateway to use; none
  of their behavior branches on ``agent_id``.
"""

from __future__ import annotations

from agent_runtime.agents import AgentRegistry
from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.diagnostics import build_run_trace
from agent_runtime.kernel import AgentRuntime, InMemoryEventPublisher
from agent_runtime.memory import InMemoryMemoryProvider, MemoryGateway
from agent_runtime.models import FakeModelProvider
from agent_runtime.policy import AllowAllPolicy, PolicyEngine, PolicyRegistry
from agent_runtime.reference_agents import make_echo_agent, make_memory_agent, make_tool_agent
from agent_runtime.tools import ToolBus, ToolRegistry
from agent_runtime.tools.examples import make_clock_tool


def _build_shared_runtime() -> tuple[AgentRuntime, InMemoryEventPublisher]:
    """One AgentRegistry, one AgentRuntime, all three reference agents
    registered side by side -- exactly the shape a real consuming project
    would use for a mix of agent kinds."""
    events = InMemoryEventPublisher()

    tool_registry = ToolRegistry()
    tool_registry.register(make_clock_tool())
    policy_registry = PolicyRegistry()
    policy_registry.register("allow-all", AllowAllPolicy())
    tool_bus = ToolBus(registry=tool_registry, policy_gate=PolicyEngine(registry=policy_registry), event_publisher=events)

    memory_gateway = MemoryGateway(provider=InMemoryMemoryProvider(), event_publisher=events)

    registry = AgentRegistry()
    registry.register(make_echo_agent(model=FakeModelProvider()))
    registry.register(make_tool_agent(tool_bus=tool_bus, tools=("clock",)))
    registry.register(make_memory_agent(memory=memory_gateway))

    return AgentRuntime(agent_resolver=registry, event_publisher=events), events


async def test_all_three_reference_agents_run_through_one_shared_runtime():
    runtime, _ = _build_shared_runtime()

    echo_result = await runtime.run(RunRequest(run_id="run-echo", agent_id="echo-agent", input="hi"))
    tool_result = await runtime.run(
        RunRequest(run_id="run-tool", agent_id="tool-agent", input={"tool_name": "clock"})
    )
    memory_result = await runtime.run(
        RunRequest(run_id="run-memory", agent_id="memory-agent", input={"action": "commit", "content": "hi"})
    )

    assert echo_result.status == RunStatus.SUCCEEDED
    assert tool_result.status == RunStatus.SUCCEEDED
    assert memory_result.status == RunStatus.SUCCEEDED


async def test_full_lifecycle_of_the_tool_agent_reconstructs_as_a_run_trace_with_a_tool_span():
    """Builds the trace from the real event history rather than special-
    casing anything -- the same AR-015 machinery any consuming project
    would use to inspect what a run actually did."""
    runtime, events = _build_shared_runtime()

    result = await runtime.run(RunRequest(run_id="run-tool-trace", agent_id="tool-agent", input={"tool_name": "clock"}))
    assert result.status == RunStatus.SUCCEEDED

    trace = build_run_trace(events.events, root_run_id="run-tool-trace")
    assert trace.status == RunStatus.SUCCEEDED
    assert trace.started_at is not None
    assert trace.ended_at is not None
    tool_spans = [span for span in trace.spans if span.component == "tool_call"]
    assert len(tool_spans) == 1
    assert tool_spans[0].ended_at is not None  # matched start/end, not an incomplete span


async def test_full_lifecycle_of_the_memory_agent_reconstructs_as_a_run_trace():
    runtime, events = _build_shared_runtime()

    result = await runtime.run(
        RunRequest(run_id="run-memory-trace", agent_id="memory-agent", input={"action": "commit", "content": "x"})
    )
    assert result.status == RunStatus.SUCCEEDED

    trace = build_run_trace(events.events, root_run_id="run-memory-trace")
    assert trace.status == RunStatus.SUCCEEDED
    assert len(trace.timeline) > 0
    assert trace.timeline[0].event_type == "RunStarted"
    assert trace.timeline[-1].event_type == "RunCompleted"


async def test_full_lifecycle_of_the_echo_agent_reconstructs_as_a_run_trace():
    runtime, events = _build_shared_runtime()

    result = await runtime.run(RunRequest(run_id="run-echo-trace", agent_id="echo-agent", input="hello"))
    assert result.status == RunStatus.SUCCEEDED

    trace = build_run_trace(events.events, root_run_id="run-echo-trace")
    assert trace.status == RunStatus.SUCCEEDED
    assert trace.duration_seconds is not None
    assert trace.duration_seconds >= 0


async def test_reference_agents_subpackage_never_imports_the_kernel_runtime_module():
    """Structural proof, not just behavioral: no reference agent's source
    reaches into ``agent_runtime.kernel.runtime`` (the module that would
    need editing to count as a "runtime modification") -- every agent is
    built entirely from the kernel's public ``agent_runtime.kernel``
    surface and other subsystem packages."""
    import re
    from pathlib import Path

    import agent_runtime.reference_agents as reference_agents_package

    package_dir = Path(reference_agents_package.__file__).parent
    offenders: list[str] = []
    for path in sorted(package_dir.glob("*.py")):
        text = path.read_text()
        if re.search(r"\bkernel\.runtime\b", text) or re.search(r"from agent_runtime\.kernel import runtime\b", text):
            offenders.append(path.name)

    assert not offenders, f"reference agents must not reach into kernel internals: {offenders}"
