"""The quickstart's entry point -- the ticket's own "desired developer
experience" shape, achieved for real:

    from agent_runtime import AgentDefinition, AgentRegistry, AgentRuntime, RunRequest

    runtime = AgentRuntime(...)
    runtime.register_agent(...)          # here: registry.register(...) -- see
                                          # agent_runtime/__init__.py's docstring
                                          # for why this is a registry method
                                          # rather than a kernel method
    result = await runtime.run(...)

Every import below is agent_runtime's public top-level surface -- nothing
reaches into a private/internal module, and nothing here is copied from
the runtime's own source tree.
"""

from __future__ import annotations

from agent_runtime import AgentDefinition, AgentRegistry, AgentRuntime, RunRequest
from agent_runtime.memory import InMemoryMemoryProvider, MemoryGateway
from agent_runtime.tools import ToolBus, ToolRegistry

from quickstart_app.agent import QuickstartAgentExecutor
from quickstart_app.model_provider import UppercaseModelProvider
from quickstart_app.tools import make_reverse_text_tool


def build_quickstart_runtime(*, with_memory: bool = True) -> AgentRuntime:
    """Configuration and component registration -- the part of the target
    developer experience that comes after the import line above.

    - one model provider: ``UppercaseModelProvider``
    - one tool: ``reverse_text``, registered in a ``ToolRegistry`` and only
      ever called through a ``ToolBus``
    - one agent: ``quickstart-agent``, composing both of the above
    - an optional memory provider: ``InMemoryMemoryProvider`` behind a
      ``MemoryGateway``, wired in when ``with_memory`` is True
    """
    tool_registry = ToolRegistry()
    tool_registry.register(make_reverse_text_tool())
    tool_bus = ToolBus(registry=tool_registry)

    memory = MemoryGateway(provider=InMemoryMemoryProvider()) if with_memory else None

    executor = QuickstartAgentExecutor(tool_bus=tool_bus, model=UppercaseModelProvider(), memory=memory)

    registry = AgentRegistry()
    registry.register(AgentDefinition(id="quickstart-agent", execution_strategy=executor, tools=("reverse_text",)))

    return AgentRuntime(agent_resolver=registry)


async def run_example() -> str:
    """Runs the quickstart agent once end to end and returns its output --
    used by both the module's own ``__main__`` block and the test suite."""
    runtime = build_quickstart_runtime()
    result = await runtime.run(RunRequest(agent_id="quickstart-agent", input="hello agent runtime"))
    if result.status.value != "succeeded":
        raise RuntimeError(f"quickstart run failed: {result.errors}")
    return result.output


if __name__ == "__main__":
    import asyncio

    print(asyncio.run(run_example()))
