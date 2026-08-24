"""Shared test doubles for delegation tests.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``delegation_doubles`` (not ``doubles``)
per this repo's established convention: every ``tests/<subpkg>/`` doubles
module needs a unique bare module name, since pytest's default "prepend"
import mode collides same-named modules across directories.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.budget import RunBudget, with_run_budget
from agent_runtime.contracts import RunContext, RunError, RunRequest
from agent_runtime.kernel import AgentNotFoundError, ExecutionOutcome, PolicyDecision, ResolvedAgent


def make_context(
    *, run_id: str = "run-1", agent_id: str = "parent-agent", constraints: dict[str, Any] | None = None
) -> RunContext:
    """Builds a RunContext the way ``AgentRuntime._execute`` does for any
    executor it delegates to: a RunBudget derived from ``constraints`` is
    always attached (AR-013), since ``ChildRunDelegator`` reads the budget
    off the context rather than off the request directly."""
    request = RunRequest(run_id=run_id, agent_id=agent_id, input={}, constraints=constraints or {})
    context = RunContext.from_request(request)
    return with_run_budget(context, RunBudget.from_constraints(request.constraints))


class FakeAgentResolver:
    """Resolves agent_id to a pre-registered executor, or raises AgentNotFoundError.
    Also records every agent_id resolved, so tests can prove a rejected child
    was never even attempted."""

    def __init__(self, executors: dict[str, Any]) -> None:
        self._executors = executors
        self.resolved_agent_ids: list[str] = []

    async def resolve(self, agent_id: str) -> ResolvedAgent:
        self.resolved_agent_ids.append(agent_id)
        try:
            executor = self._executors[agent_id]
        except KeyError:
            raise AgentNotFoundError(agent_id) from None
        return ResolvedAgent(agent_id=agent_id, executor=executor)


class EchoExecutor:
    """Succeeds immediately, echoing the request's input as output."""

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        return ExecutionOutcome.ok(output=context.request.input)


class FailingOutcomeExecutor:
    """Returns a FAILED ExecutionOutcome instead of raising."""

    def __init__(self, *, category: str = "domain_error", message: str = "the child decided this failed") -> None:
        self._category = category
        self._message = message

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        return ExecutionOutcome.fail(
            [RunError(category=self._category, message=self._message, source="fake_child_agent")]
        )


class ContainmentPolicyGate:
    """Answers ``child_run_failure`` with a fixed containment decision; allows everything else."""

    def __init__(self, *, contain: bool) -> None:
        self._contain = contain
        self.evaluated_actions: list[str] = []

    async def evaluate(
        self, *, action: str, context: RunContext, metadata: dict[str, Any] | None = None
    ) -> PolicyDecision:
        self.evaluated_actions.append(action)
        if action == "child_run_failure":
            if self._contain:
                return PolicyDecision.allow(action=action, reason="test: containing child failure")
            return PolicyDecision.deny(
                action=action, policy_id="test-propagate", reason="test: propagating child failure"
            )
        return PolicyDecision.allow(action=action)
