"""BackgroundRuns: tracked, deduplicated, cancellable runs."""

from __future__ import annotations

import asyncio

from agent_runtime.contracts import RunContext, RunRequest
from agent_runtime.delegation import BackgroundRuns
from agent_runtime.kernel import AgentRuntime, ExecutionOutcome, ResolvedAgent, get_run_control


class Waits:
    def __init__(self):
        self.release = asyncio.Event()

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        waiter = asyncio.ensure_future(self.release.wait())
        cancel = asyncio.ensure_future(context.cancellation_token.wait())
        await asyncio.wait({waiter, cancel}, return_when=asyncio.FIRST_COMPLETED)
        waiter.cancel()
        cancel.cancel()
        get_run_control(context).raise_if_cancelled()
        return ExecutionOutcome.ok()


class Resolver:
    def __init__(self, executor):
        self.executor = executor

    async def resolve(self, agent_id):
        return ResolvedAgent(agent_id=agent_id, executor=self.executor)


async def test_submit_dedupe_cancel_and_drain():
    executor = Waits()
    background = BackgroundRuns(AgentRuntime(agent_resolver=Resolver(executor)))
    first = background.submit(RunRequest(agent_id="r", session_id="s1", parent_run_id="run_parent"), key="reflect:s1")
    assert first is not None
    assert background.submit(RunRequest(agent_id="r", session_id="s1"), key="reflect:s1") is None
    other = background.submit(RunRequest(agent_id="r", session_id="s2"), key="reflect:s2")
    assert len(background.active()) == 2
    assert background.cancel(session_id="s1", reason="story_reset") == 1
    executor.release.set()
    assert await background.drain(timeout=1.0)
    statuses = {r["sessionId"]: r["status"] for r in background.recent() if r["status"] != "rejected_duplicate"}
    assert statuses == {"s1": "cancelled", "s2": "succeeded"}
    assert (await first.result()).parent_run_id == "run_parent"
    assert other is not None and background.active() == []


async def test_capacity_limit_rejects_extra_work():
    executor = Waits()
    background = BackgroundRuns(AgentRuntime(agent_resolver=Resolver(executor)), max_active=1)
    assert background.submit(RunRequest(agent_id="r")) is not None
    assert background.submit(RunRequest(agent_id="r")) is None
    executor.release.set()
    await background.drain(timeout=1.0)
