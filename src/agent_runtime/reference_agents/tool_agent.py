"""Tool Agent — the reference agent exercising the Tool Bus (AR-017).

Proves tool selection, the Tool Bus's single invocation path, capability
permissions, and policy evaluation, all through the *same* mechanism a real
executor would use (project rule 8: all tool execution goes through the
Tool Bus — this executor calls ``ToolBus.invoke``, never a tool's handler
directly). "Tool selection" is deliberately data-driven: the run's input
names which registered tool to call, so which tool actually runs is a
per-request configuration choice, not a branch on ``agent_id`` (rule 5).
"""

from __future__ import annotations

from typing import Any

from agent_runtime.agents import AgentDefinition
from agent_runtime.contracts import RunContext, RunError
from agent_runtime.kernel import ExecutionOutcome
from agent_runtime.policy import CapabilitySet
from agent_runtime.tools import ToolBus, ToolCall


class ToolAgentExecutor:
    """Selects a tool named by ``context.request.input['tool_name']`` and
    invokes it (with its arguments) through ``tool_bus``.

    Reads any capabilities granted to this run off
    ``context.granted_capabilities`` (the dynamic-context-attribute pattern
    used throughout this runtime, e.g. by ``PolicyEngine`` -- AR-007) and
    passes them straight through to ``ToolBus.invoke``, so a tool declaring
    ``required_capability`` is genuinely gated on what this run was granted,
    not on anything the executor invents itself.
    """

    def __init__(self, *, tool_bus: ToolBus) -> None:
        self._tool_bus = tool_bus

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        selection: dict[str, Any] = context.request.input or {}
        tool_name = selection.get("tool_name")
        if not tool_name:
            return ExecutionOutcome.fail(
                [
                    RunError(
                        category="invalid_input",
                        message="input must include a 'tool_name' naming which registered tool to call",
                        source="tool_agent",
                    )
                ]
            )

        call = ToolCall(tool_name=tool_name, arguments=selection.get("arguments", {}), run_id=context.run_id)

        capabilities = getattr(context, "granted_capabilities", None)
        granted = capabilities.granted if isinstance(capabilities, CapabilitySet) else frozenset()

        result = await self._tool_bus.invoke(call, context=context, granted_capabilities=granted)

        if result.status.is_success:
            return ExecutionOutcome.ok(output=result.output, usage=result.usage)

        error = result.error or RunError(
            category="tool_failed",
            message=f"tool call for {tool_name!r} ended with status {result.status.value}",
            source="tool_agent",
        )
        return ExecutionOutcome.fail([error], usage=result.usage, diagnostics={"tool_result_status": result.status.value})


def make_tool_agent(*, agent_id: str = "tool-agent", tool_bus: ToolBus, tools: tuple[str, ...] = ()) -> AgentDefinition:
    """Build a ready-to-register Tool Agent ``AgentDefinition`` from a ``tool_bus``.

    ``tools`` is purely declarative (which tool names this agent is expected
    to call -- for ``AgentRegistry``'s optional ``known_tools`` catalog
    check, AR-003); the executor itself will call whatever tool name a given
    run's input actually names, resolved live against ``tool_bus``'s own
    registry.
    """
    return AgentDefinition(id=agent_id, execution_strategy=ToolAgentExecutor(tool_bus=tool_bus), tools=tools)
