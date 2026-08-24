"""Built-in ``Policy`` implementations (AR-007).

Ship real, working policies in the package itself rather than only in
tests — the same role ``FakeModelProvider`` (AR-005) and
``make_clock_tool`` (AR-006) play for their subsystems.
``RequireCapabilityPolicy`` in particular is what actually exercises
``Capability``/``CapabilitySet`` end to end: without it, this ticket's
capability/policy split would have no policy that reads a capability at all.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext
from agent_runtime.kernel import PolicyDecision
from agent_runtime.policy.capability import CapabilitySet


class AllowAllPolicy:
    """Allows every action. A named, registrable counterpart to the kernel's
    ``AllowAllPolicyGate`` for use as one policy among several in a
    ``PolicyEngine``."""

    async def evaluate(
        self,
        *,
        action: str,
        context: RunContext,
        capabilities: CapabilitySet,
        metadata: dict[str, Any] | None = None,
    ) -> PolicyDecision:
        return PolicyDecision.allow(action=action, policy_id="allow-all")


class DenyAllPolicy:
    """Denies every action. Useful for deny-by-default configurations and tests."""

    def __init__(self, *, reason: str = "denied by policy") -> None:
        self._reason = reason

    async def evaluate(
        self,
        *,
        action: str,
        context: RunContext,
        capabilities: CapabilitySet,
        metadata: dict[str, Any] | None = None,
    ) -> PolicyDecision:
        return PolicyDecision.deny(action=action, policy_id="deny-all", reason=self._reason)


class RequireCapabilityPolicy:
    """Allows an action only if a specific capability has been granted.

    The straightforward bridge between ``Capability``/``CapabilitySet`` and
    an actual permission decision: capabilities alone don't decide anything
    (project rule 11) — a policy like this one does.
    """

    def __init__(self, capability_name: str) -> None:
        self._capability_name = capability_name

    async def evaluate(
        self,
        *,
        action: str,
        context: RunContext,
        capabilities: CapabilitySet,
        metadata: dict[str, Any] | None = None,
    ) -> PolicyDecision:
        if capabilities.has(self._capability_name):
            return PolicyDecision.allow(action=action, policy_id="require-capability")
        return PolicyDecision.deny(
            action=action,
            policy_id="require-capability",
            reason=f"missing required capability: {self._capability_name!r}",
            metadata={"required_capability": self._capability_name},
        )
