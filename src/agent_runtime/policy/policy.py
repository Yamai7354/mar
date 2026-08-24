"""``Policy`` — a single named rule deciding whether an action is permitted (AR-007).

Deliberately reuses the kernel's ``PolicyDecision`` (AR-002) rather than
inventing a parallel decision shape — the same "reuse the kernel's seams"
pattern AR-006's ``ToolBus`` already established for ``PolicyGate`` and
``EventPublisher``: one decision contract, produced identically whether it
came from the kernel's own pre-/post-run checkpoints, a ``PolicyEngine``
combining several ``Policy``s, or a single ``Policy`` in isolation.

``Policy`` is intentionally a *richer* protocol than the kernel's
``PolicyGate`` — it also receives the caller's ``CapabilitySet`` — because a
``Policy`` is ``PolicyEngine``'s own internal seam, never called directly by
the kernel or ``ToolBus``. ``PolicyEngine`` is what actually satisfies
``PolicyGate`` (matching its narrower, fixed signature) and is responsible
for sourcing the ``CapabilitySet`` each ``Policy`` needs.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from agent_runtime.contracts import RunContext
from agent_runtime.kernel import PolicyDecision
from agent_runtime.policy.capability import CapabilitySet


@runtime_checkable
class Policy(Protocol):
    """A single rule: given an action, the run's context, and the caller's
    granted capabilities, decide whether the action is permitted."""

    async def evaluate(
        self,
        *,
        action: str,
        context: RunContext,
        capabilities: CapabilitySet,
        metadata: dict[str, Any] | None = None,
    ) -> PolicyDecision: ...
