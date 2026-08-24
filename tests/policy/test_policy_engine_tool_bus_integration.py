"""Integration: a PolicyEngine, wired straight in as ToolBus's policy_gate,
actually gates a tool call — proving the same PolicyEngine that can gate a
run (AR-002) can gate a tool invocation (AR-006) with no adapter, since both
depend on the identical PolicyGate protocol.
"""

from __future__ import annotations

import asyncio

from agent_runtime.tools import Tool, ToolBus, ToolCall, ToolRegistry, ToolResultStatus
from agent_runtime.policy import CapabilitySet, PolicyEngine, PolicyRegistry, RequireCapabilityPolicy
from policy_doubles import make_context


async def _echo(arguments, context):
    return arguments


def _bus_requiring(capability_name: str) -> ToolBus:
    tool_registry = ToolRegistry()
    tool_registry.register(Tool(name="echo", handler=_echo))

    policy_registry = PolicyRegistry()
    policy_registry.register("require", RequireCapabilityPolicy(capability_name))
    engine = PolicyEngine(registry=policy_registry)

    return ToolBus(registry=tool_registry, policy_gate=engine)


def test_tool_bus_denies_call_when_policy_engine_requires_missing_capability():
    bus = _bus_requiring("dangerous")
    call = ToolCall(tool_name="echo", arguments={})

    result = asyncio.run(bus.invoke(call, context=make_context()))

    assert result.status is ToolResultStatus.DENIED


def test_tool_bus_allows_call_when_context_carries_the_required_capability():
    bus = _bus_requiring("dangerous")
    call = ToolCall(tool_name="echo", arguments={})
    context = make_context(granted_capabilities=CapabilitySet.of("dangerous"))

    result = asyncio.run(bus.invoke(call, context=context))

    assert result.status is ToolResultStatus.SUCCEEDED
