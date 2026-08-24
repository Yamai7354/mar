"""AR-017: Reference Agents and Integration Tests.

Three real, dependency-free ``AgentExecutor`` implementations -- Echo,
Tool, and Memory -- proving the framework works end to end before a real
project (Mina Next, AR-018) integrates against it. Each is composed
entirely from existing runtime seams (``ModelProvider``, ``ToolBus``,
``MemoryGateway``) with no agent-specific branching anywhere in the
runtime (project rule 5), no kernel modification, and no vendor
dependency -- the same "ships a real, dependency-free reference
implementation" pattern as ``FakeModelProvider`` (AR-005), ``make_clock_tool``
(AR-006), and ``InMemoryMemoryProvider`` (AR-009), which is exactly what
these agents are built from by default.

Each ``make_*_agent(...)`` factory returns a ready-to-register
``AgentDefinition`` (AR-003): an agent here is *defined* entirely through
what's passed to that factory (which model, tool bus, or memory gateway),
never through code that knows a specific agent id exists.
"""

from __future__ import annotations

from agent_runtime.reference_agents.echo_agent import EchoAgentExecutor, make_echo_agent
from agent_runtime.reference_agents.memory_agent import MemoryAgentExecutor, make_memory_agent
from agent_runtime.reference_agents.tool_agent import ToolAgentExecutor, make_tool_agent

__all__ = [
    "EchoAgentExecutor",
    "MemoryAgentExecutor",
    "ToolAgentExecutor",
    "make_echo_agent",
    "make_memory_agent",
    "make_tool_agent",
]
