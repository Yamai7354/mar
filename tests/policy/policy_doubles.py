"""Shared test doubles for policy tests.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``policy_doubles`` (not ``doubles``) per
this repo's established convention: every ``tests/<subpkg>/`` doubles
module needs a unique bare module name, since pytest's default "prepend"
import mode collides same-named modules across directories.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext, RunRequest
from agent_runtime.kernel import PolicyDecision
from agent_runtime.policy.capability import CapabilitySet


def make_context(
    *, run_id: str = "run-1", agent_id: str = "agent-1", granted_capabilities: CapabilitySet | None = None
) -> RunContext:
    request = RunRequest(run_id=run_id, agent_id=agent_id, input={})
    context = RunContext.from_request(request)
    if granted_capabilities is not None:
        context = context.model_copy(update={"granted_capabilities": granted_capabilities})
    return context


class CountingPolicy:
    """Records every call it receives and always allows, so tests can prove
    (or disprove) that a later policy in a sequence was ever evaluated."""

    def __init__(self) -> None:
        self.calls = 0

    async def evaluate(
        self,
        *,
        action: str,
        context: RunContext,
        capabilities: CapabilitySet,
        metadata: dict[str, Any] | None = None,
    ) -> PolicyDecision:
        self.calls += 1
        return PolicyDecision.allow(action=action, policy_id="counting")
