"""``PolicyEngine`` — combines named ``Policy``s into the kernel's ``PolicyGate`` seam (AR-007).

Satisfies ``agent_runtime.kernel.PolicyGate`` directly (matching
``AgentRegistry``'s/``ModelRegistry``'s/``ToolRegistry``'s pattern of
implementing the protocol the thing they compose is for), so a
``PolicyEngine`` drops straight into ``AgentRuntime(policy_gate=...)`` or
``ToolBus(policy_gate=...)`` with no adapter needed.

``PolicyGate.evaluate`` has a fixed signature (``action``, ``context``,
``metadata``) that callers never extend with a capabilities argument, so
this engine reads the caller's ``CapabilitySet`` off
``context.granted_capabilities`` if present (an ``Any``-typed field, since
``RunContext`` allows extra attributes) — the same pattern AR-002's kernel
uses to thread ``cancellation_token`` through ``RunContext`` without growing
AR-001's core contract.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from agent_runtime.contracts import RunContext
from agent_runtime.kernel import PolicyDecision
from agent_runtime.policy.capability import CapabilitySet
from agent_runtime.policy.registry import PolicyRegistry


class PolicyEngine:
    """Evaluates one or more registered ``Policy``s for an action, deny-overrides.

    ``evaluate`` (satisfying ``PolicyGate``) checks every currently
    registered policy — a simple, safe default for "this engine is the
    single gate for a runtime/tool bus". ``evaluate_named`` checks only a
    given subset (e.g. the specific policy names an ``AgentDefinition``
    declares) for callers that want more targeted control; wiring a
    particular agent's declared policies to this engine is left to that
    agent's ``AgentExecutor`` composition, the same way resolving
    ``AgentDefinition.model``/``.tools`` is (project rule 17: this ticket
    provides the mechanism, not an auto-wiring the kernel would have to
    know about).

    Evaluation stops at the first denial (deny-overrides) — later policies
    in the sequence are never evaluated once one has denied.
    """

    def __init__(self, *, registry: PolicyRegistry) -> None:
        self._registry = registry

    async def evaluate(
        self, *, action: str, context: RunContext, metadata: dict[str, Any] | None = None
    ) -> PolicyDecision:
        """Satisfies ``PolicyGate``: evaluates every registered policy."""
        return await self.evaluate_named(
            self._registry.list_names(), action=action, context=context, metadata=metadata
        )

    async def evaluate_named(
        self,
        policy_names: Iterable[str],
        *,
        action: str,
        context: RunContext,
        metadata: dict[str, Any] | None = None,
    ) -> PolicyDecision:
        """Evaluate exactly ``policy_names`` (in order), deny-overrides."""
        capabilities = getattr(context, "granted_capabilities", None)
        if not isinstance(capabilities, CapabilitySet):
            capabilities = CapabilitySet()

        names = tuple(policy_names)
        evaluated: list[str] = []
        for name in names:
            policy = self._registry.get(name)
            decision = await policy.evaluate(
                action=action, context=context, capabilities=capabilities, metadata=metadata
            )
            if not decision.allowed:
                return decision
            evaluated.append(name)

        if not evaluated:
            return PolicyDecision.allow(
                action=action, policy_id="policy-engine-empty", reason="no policies configured"
            )
        return PolicyDecision.allow(
            action=action,
            policy_id="policy-engine",
            reason=f"all {len(evaluated)} evaluated polic{'y' if len(evaluated) == 1 else 'ies'} allowed",
            metadata={"evaluated_policies": evaluated},
        )
