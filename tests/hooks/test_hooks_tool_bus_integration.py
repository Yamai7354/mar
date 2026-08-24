"""Integration: a HookDispatcher fires BEFORE_TOOL/AFTER_TOOL around a real
ToolBus.invoke call — proving hooks compose with AR-006's Tool Bus exactly
the way project rule 20 intends: an application's own composition (here,
standing in for an AgentExecutor) calls ``dispatch`` at the points it
cares about, with no changes to ToolBus itself.
"""

from __future__ import annotations

import asyncio

from agent_runtime.hooks import HookDispatcher, HookPoint, HookRegistry
from agent_runtime.tools import Tool, ToolBus, ToolCall, ToolRegistry, ToolResultStatus
from hook_doubles import CountingHook, make_context


async def _echo(arguments, context):
    return arguments


def test_before_and_after_tool_hooks_fire_around_a_real_tool_bus_call():
    tool_registry = ToolRegistry()
    tool_registry.register(Tool(name="echo", handler=_echo))
    bus = ToolBus(registry=tool_registry)

    hook_registry = HookRegistry()
    hook = CountingHook()
    hook_registry.register("audit", hook)
    dispatcher = HookDispatcher(registry=hook_registry)

    context = make_context()
    call = ToolCall(tool_name="echo", arguments={"x": 1})

    async def run() -> ToolResultStatus:
        await dispatcher.dispatch(
            HookPoint.BEFORE_TOOL, ["audit"], context=context, payload={"tool_name": call.tool_name}
        )
        result = await bus.invoke(call, context=context)
        await dispatcher.dispatch(
            HookPoint.AFTER_TOOL,
            ["audit"],
            context=context,
            payload={"tool_name": call.tool_name, "status": result.status.value},
        )
        return result.status

    status = asyncio.run(run())

    assert status is ToolResultStatus.SUCCEEDED
    assert len(hook.calls) == 2
    assert hook.calls[0][0] is HookPoint.BEFORE_TOOL
    assert hook.calls[1][0] is HookPoint.AFTER_TOOL
    assert hook.calls[1][2]["status"] == "succeeded"


def test_a_failing_hook_does_not_prevent_the_tool_call_from_running():
    from hook_doubles import FailingHook

    tool_registry = ToolRegistry()
    tool_registry.register(Tool(name="echo", handler=_echo))
    bus = ToolBus(registry=tool_registry)

    hook_registry = HookRegistry()
    hook_registry.register("broken", FailingHook())
    dispatcher = HookDispatcher(registry=hook_registry)

    context = make_context()
    call = ToolCall(tool_name="echo", arguments={})

    async def run() -> ToolResultStatus:
        await dispatcher.dispatch(HookPoint.BEFORE_TOOL, ["broken"], context=context)
        result = await bus.invoke(call, context=context)
        return result.status

    status = asyncio.run(run())

    assert status is ToolResultStatus.SUCCEEDED
