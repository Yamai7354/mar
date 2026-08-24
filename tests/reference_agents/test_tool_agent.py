"""Tests for the Tool Agent (AR-017): tool selection, the Tool Bus,
capability permissions, and policy evaluation, all exercised through a real
``AgentRuntime`` -- the executor never calls a tool handler directly
(project rule 8)."""

from __future__ import annotations

from agent_runtime.agents import AgentRegistry
from agent_runtime.contracts import RunContext, RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime, InMemoryEventPublisher
from agent_runtime.policy import (
    AllowAllPolicy,
    CapabilitySet,
    DenyAllPolicy,
    PolicyEngine,
    PolicyRegistry,
    RequireCapabilityPolicy,
)
from agent_runtime.reference_agents import make_tool_agent
from agent_runtime.reference_agents.tool_agent import ToolAgentExecutor
from agent_runtime.tools import ToolBus, ToolRegistry
from agent_runtime.tools.examples import make_clock_tool
from agent_runtime.tools.tool import Tool


async def _secret_handler(arguments, context):
    return "top secret"


def _secret_tool() -> Tool:
    return Tool(name="secret", handler=_secret_handler, required_capability="secret_access")


def _build_runtime(*, tool_bus: ToolBus) -> tuple[AgentRuntime, InMemoryEventPublisher]:
    events = InMemoryEventPublisher()
    registry = AgentRegistry()
    registry.register(make_tool_agent(tool_bus=tool_bus))
    return AgentRuntime(agent_resolver=registry, event_publisher=events), events


def _allow_all_tool_bus(*tools: Tool, event_publisher=None) -> ToolBus:
    tool_registry = ToolRegistry()
    for tool in tools:
        tool_registry.register(tool)
    policy_registry = PolicyRegistry()
    policy_registry.register("allow-all", AllowAllPolicy())
    return ToolBus(registry=tool_registry, policy_gate=PolicyEngine(registry=policy_registry), event_publisher=event_publisher)


async def test_tool_selection_calls_the_named_tool_through_the_bus():
    events = InMemoryEventPublisher()
    tool_bus = _allow_all_tool_bus(make_clock_tool(), event_publisher=events)
    runtime, _ = _build_runtime(tool_bus=tool_bus)

    result = await runtime.run(RunRequest(agent_id="tool-agent", input={"tool_name": "clock", "arguments": {}}))

    assert result.status == RunStatus.SUCCEEDED
    assert isinstance(result.output, str) and result.output  # the clock tool's ISO timestamp
    assert tool_bus.call_count == 1


async def test_missing_tool_name_in_input_is_a_clean_failure_not_a_crash():
    tool_bus = _allow_all_tool_bus(make_clock_tool())
    runtime, _ = _build_runtime(tool_bus=tool_bus)

    result = await runtime.run(RunRequest(agent_id="tool-agent", input={"arguments": {}}))

    assert result.status == RunStatus.FAILED
    assert result.errors[0].category == "invalid_input"


async def test_unknown_tool_name_reports_tool_not_found_via_the_bus():
    tool_bus = _allow_all_tool_bus(make_clock_tool())
    runtime, _ = _build_runtime(tool_bus=tool_bus)

    result = await runtime.run(RunRequest(agent_id="tool-agent", input={"tool_name": "does-not-exist"}))

    assert result.status == RunStatus.FAILED
    assert result.errors[0].category == "tool_not_found"


async def test_missing_capability_is_denied_as_unauthorized():
    tool_bus = _allow_all_tool_bus(_secret_tool())
    runtime, _ = _build_runtime(tool_bus=tool_bus)

    result = await runtime.run(RunRequest(agent_id="tool-agent", input={"tool_name": "secret"}))

    assert result.status == RunStatus.FAILED
    assert result.errors[0].category == "unauthorized"


async def test_granted_capability_permits_the_call():
    """Capabilities are read off ``context.granted_capabilities`` (the
    dynamic-context-attribute pattern), so this drives the executor
    directly against a hand-built context rather than through
    ``AgentRuntime.run`` -- the kernel itself has no built-in mechanism yet
    for a caller to grant per-run capabilities."""
    tool_registry = ToolRegistry()
    tool_registry.register(_secret_tool())
    policy_registry = PolicyRegistry()
    policy_registry.register("require-secret", RequireCapabilityPolicy("secret_access"))
    tool_bus = ToolBus(registry=tool_registry, policy_gate=PolicyEngine(registry=policy_registry))
    executor = ToolAgentExecutor(tool_bus=tool_bus)

    request = RunRequest(agent_id="tool-agent", input={"tool_name": "secret"})
    context = RunContext.from_request(request).model_copy(
        update={"granted_capabilities": CapabilitySet.of("secret_access")}
    )

    outcome = await executor.execute(context)
    assert outcome.status == RunStatus.SUCCEEDED
    assert outcome.output == "top secret"


async def test_policy_evaluation_denies_a_capability_free_tool_call():
    """The clock tool declares no ``required_capability`` at all, so this
    specifically exercises the *policy* gate (not the capability gate) --
    proving ``ToolAgentExecutor`` really does go through
    ``ToolBus.invoke``'s policy checkpoint, not around it."""
    tool_registry = ToolRegistry()
    tool_registry.register(make_clock_tool())
    policy_registry = PolicyRegistry()
    policy_registry.register("deny-all", DenyAllPolicy(reason="no tool calls allowed right now"))
    tool_bus = ToolBus(registry=tool_registry, policy_gate=PolicyEngine(registry=policy_registry))
    runtime, _ = _build_runtime(tool_bus=tool_bus)

    result = await runtime.run(RunRequest(agent_id="tool-agent", input={"tool_name": "clock"}))

    assert result.status == RunStatus.FAILED
    assert result.errors[0].category == "policy_denied"
    assert result.errors[0].message == "no tool calls allowed right now"


async def test_full_run_lifecycle_publishes_tool_requested_and_completed_events():
    # Both the ToolBus and the AgentRuntime are given the same
    # InMemoryEventPublisher, so a single event stream carries both the
    # run's own lifecycle events and the tool call's.
    events = InMemoryEventPublisher()
    tool_bus = _allow_all_tool_bus(make_clock_tool(), event_publisher=events)
    registry = AgentRegistry()
    registry.register(make_tool_agent(tool_bus=tool_bus))
    runtime = AgentRuntime(agent_resolver=registry, event_publisher=events)

    result = await runtime.run(RunRequest(run_id="run-tool-1", agent_id="tool-agent", input={"tool_name": "clock"}))

    assert result.status == RunStatus.SUCCEEDED
    event_types = [event.event_type for event in events.events]
    assert "ToolRequested" in event_types
    assert "ToolCompleted" in event_types
    assert event_types[0] == "RunStarted"
    assert event_types[-1] == "RunCompleted"
