"""Shared test doubles for budget tests.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``budget_doubles`` (not ``doubles``) per
this repo's established convention: every ``tests/<subpkg>/`` doubles
module needs a unique bare module name, since pytest's default "prepend"
import mode collides same-named modules across directories.
"""

from __future__ import annotations

import asyncio

from agent_runtime.contracts import RunContext, RunRequest, UsageRecord
from agent_runtime.kernel import AgentNotFoundError, ExecutionOutcome, ResolvedAgent


def make_context(*, run_id: str = "run-1", agent_id: str = "agent-1") -> RunContext:
    request = RunRequest(run_id=run_id, agent_id=agent_id, input={})
    return RunContext.from_request(request)


class FakeAgentResolver:
    """Resolves agent_id to a pre-registered executor, or raises AgentNotFoundError."""

    def __init__(self, executors: dict[str, object]) -> None:
        self._executors = executors

    async def resolve(self, agent_id: str) -> ResolvedAgent:
        try:
            executor = self._executors[agent_id]
        except KeyError:
            raise AgentNotFoundError(agent_id) from None
        return ResolvedAgent(agent_id=agent_id, executor=executor)  # type: ignore[arg-type]


class SlowExecutor:
    """Sleeps for ``delay_seconds`` before succeeding — for exercising timeouts."""

    def __init__(self, delay_seconds: float) -> None:
        self._delay_seconds = delay_seconds

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        await asyncio.sleep(self._delay_seconds)
        return ExecutionOutcome.ok(output="done")


class UsageReportingExecutor:
    """Succeeds, reporting a caller-supplied UsageRecord — for exercising post-execution budget checks."""

    def __init__(self, usage: UsageRecord) -> None:
        self._usage = usage

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        return ExecutionOutcome.ok(output="done", usage=self._usage)
