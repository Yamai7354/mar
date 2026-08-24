"""Shared test doubles for tools tests: fakes/stubs satisfying the kernel's
protocols as reused by ``ToolBus``.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``tool_doubles`` (not ``doubles``) per this
repo's established convention: every ``tests/<subpkg>/`` doubles module needs
a unique bare module name, since pytest's default "prepend" import mode
collides same-named modules across directories.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext
from agent_runtime.kernel import PolicyDecision


class DenyingPolicyGate:
    """Denies one specific action (or everything, if deny_action is None); allows the rest."""

    def __init__(self, *, deny_action: str | None = None, reason: str = "denied by test policy") -> None:
        self._deny_action = deny_action
        self._reason = reason

    async def evaluate(
        self, *, action: str, context: RunContext, metadata: dict[str, Any] | None = None
    ) -> PolicyDecision:
        if self._deny_action is None or action == self._deny_action:
            return PolicyDecision.deny(action=action, policy_id="test-deny", reason=self._reason)
        return PolicyDecision.allow(action=action)


class RecordingEventPublisher:
    """Keeps every published event in memory, in order (local copy to avoid a
    kernel-test-only dependency; behaves like ``InMemoryEventPublisher``)."""

    def __init__(self) -> None:
        self.events: list[Any] = []

    def publish(self, event: Any) -> None:
        self.events.append(event)


def make_context(*, run_id: str = "run-1", agent_id: str = "agent-1") -> RunContext:
    from agent_runtime.contracts import RunRequest

    request = RunRequest(run_id=run_id, agent_id=agent_id, input={})
    return RunContext.from_request(request)
