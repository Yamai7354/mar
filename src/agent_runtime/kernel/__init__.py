"""AR-002: Runtime kernel — the minimal central execution coordinator.

Exposes ``AgentRuntime`` (``run`` / ``stream`` / ``cancel``) plus the
protocols it depends on (``AgentResolver``, ``AgentExecutor``, ``PolicyGate``,
``EventPublisher``) and the default, dependency-free implementations used
when a real one hasn't been wired up yet. See ``runtime.py`` for the
coordination flow and the architectural constraints it follows.
"""

from agent_runtime.kernel.defaults import AllowAllPolicyGate, InMemoryEventPublisher, NullEventPublisher
from agent_runtime.kernel.execution import ExecutionOutcome
from agent_runtime.kernel.protocols import (
    AgentExecutor,
    AgentNotFoundError,
    AgentResolver,
    EventPublisher,
    PolicyDecision,
    PolicyGate,
    ResolvedAgent,
)
from agent_runtime.kernel.runtime import AgentRuntime

__all__ = [
    "AgentExecutor",
    "AgentNotFoundError",
    "AgentResolver",
    "AgentRuntime",
    "AllowAllPolicyGate",
    "EventPublisher",
    "ExecutionOutcome",
    "InMemoryEventPublisher",
    "NullEventPublisher",
    "PolicyDecision",
    "PolicyGate",
    "ResolvedAgent",
]
