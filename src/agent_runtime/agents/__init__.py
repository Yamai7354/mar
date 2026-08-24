"""AR-003: Agent definition and registry.

Exposes ``AgentDefinition`` — a modular composition of an agent (model,
memory, tools, policies, hooks, context providers, capabilities, all
referenced by id, plus the live ``AgentExecutor`` that actually runs it) —
and ``AgentRegistry``, which resolves ``agent_id -> ResolvedAgent`` and
satisfies the kernel's ``AgentResolver`` protocol directly: pass an
``AgentRegistry`` straight into ``AgentRuntime(agent_resolver=...)``.

Agents differ only through configuration and injected objects; nothing
here — or anywhere else in the runtime — branches on a specific agent id
(project rule 5).
"""

from agent_runtime.agents.definition import AgentDefinition, InvalidAgentDefinitionError
from agent_runtime.agents.registry import AgentRegistry, DuplicateAgentError, UnknownComponentReferenceError

__all__ = [
    "AgentDefinition",
    "AgentRegistry",
    "DuplicateAgentError",
    "InvalidAgentDefinitionError",
    "UnknownComponentReferenceError",
]
