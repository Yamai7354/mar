"""Shared test doubles for kernel tests: fakes/stubs satisfying the kernel's protocols.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory.
"""

from __future__ import annotations

import asyncio
from typing import Any

from agent_runtime.contracts import RunContext, RunError, RunStatus
from agent_runtime.kernel import AgentNotFoundError, ExecutionOutcome, PolicyDecision, ResolvedAgent


class FakeAgentResolver:
    """Resolves agent_id to a pre-registered executor, or raises AgentNotFoundError."""

    def __init__(self, executors: dict[str, Any]) -> None:
        self._executors = executors

    async def resolve(self, agent_id: str) -> ResolvedAgent:
        try:
            executor = self._executors[agent_id]
        except KeyError:
            raise AgentNotFoundError(agent_id) from None
        return ResolvedAgent(agent_id=agent_id, executor=executor)


class EchoExecutor:
    """Succeeds immediately, echoing the request's input as output."""

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        return ExecutionOutcome.ok(output=context.request.input)


class FailingExecutor:
    """Always raises, to exercise the kernel's execution_error path."""

    def __init__(self, exc: Exception | None = None) -> None:
        self._exc = exc or RuntimeError("executor exploded")

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        raise self._exc


class ReportsFailureExecutor:
    """Returns a FAILED ExecutionOutcome instead of raising."""

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        return ExecutionOutcome.fail(
            [RunError(category="domain_error", message="the agent decided this failed", source="fake_agent")]
        )


class CancellationAwareExecutor:
    """Signals ``started`` on entry, then waits for the kernel's cancellation token."""

    def __init__(self) -> None:
        self.started = asyncio.Event()

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        self.started.set()
        token: asyncio.Event = context.cancellation_token
        await token.wait()
        return ExecutionOutcome.fail(
            [RunError(category="cancelled", message="observed cancellation mid-execution", source="fake_agent")],
            status=RunStatus.CANCELLED,
        )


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


class ControllablePolicyGate:
    """A PolicyGate whose evaluate() blocks until the test releases it.

    Lets tests deterministically interleave a ``cancel()`` call with an
    in-flight run, without relying on asyncio scheduling-order assumptions.
    """

    def __init__(self) -> None:
        self.evaluate_called = asyncio.Event()
        self.release = asyncio.Event()

    async def evaluate(
        self, *, action: str, context: RunContext, metadata: dict[str, Any] | None = None
    ) -> PolicyDecision:
        self.evaluate_called.set()
        await self.release.wait()
        return PolicyDecision.allow(action=action)
