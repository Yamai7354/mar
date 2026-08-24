"""Default, dependency-free implementations of the kernel's protocols.

These let ``AgentRuntime`` operate standalone before the tickets that own
the real implementations (AR-004, AR-007) land, and give tests a ready-made
permissive/observable double without every test writing its own.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext, RuntimeEvent
from agent_runtime.kernel.protocols import PolicyDecision


class AllowAllPolicyGate:
    """Default PolicyGate: allows every action.

    A real deployment should inject AR-007's PolicyEngine (or any other
    PolicyGate implementation) instead. This exists purely so the kernel is
    usable before that ticket exists, and so tests that don't care about
    policy don't need to supply one.
    """

    async def evaluate(
        self, *, action: str, context: RunContext, metadata: dict[str, Any] | None = None
    ) -> PolicyDecision:
        return PolicyDecision.allow(action=action)


class NullEventPublisher:
    """Default EventPublisher: discards every event."""

    def publish(self, event: RuntimeEvent) -> None:
        return None


class InMemoryEventPublisher:
    """An EventPublisher that keeps every published event in memory, in order.

    Useful for tests and small tools; not intended for long-running
    production use since it never evicts.
    """

    def __init__(self) -> None:
        self.events: list[RuntimeEvent] = []

    def publish(self, event: RuntimeEvent) -> None:
        self.events.append(event)
