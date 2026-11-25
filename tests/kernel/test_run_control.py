"""Run control: live events, session serialization, commit-aware cancellation/deadlines/budgets."""

from __future__ import annotations

import asyncio
import concurrent.futures
import threading
import time

from agent_runtime.contracts import RunContext, RunRequest, RunStatus, UsageRecord
from agent_runtime.kernel import (
    AgentRuntime,
    ExecutionOutcome,
    PolicyDecision,
    RunCancelledError,
    current_run_control,
    get_run_control,
)

from doubles import FakeAgentResolver


class FnExecutor:
    def __init__(self, fn):
        self._fn = fn

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        return await self._fn(context)


def runtime_for(fn, **kwargs) -> AgentRuntime:
    return AgentRuntime(agent_resolver=FakeAgentResolver({"a": FnExecutor(fn)}), **kwargs)


async def test_events_emitted_during_execution_are_streamed_before_the_run_finishes():
    release = asyncio.Event()

    async def body(context):
        control = get_run_control(context)
        control.emit("StageStarted", {"stage": "one"})
        await release.wait()
        return ExecutionOutcome.ok("done")

    runtime = runtime_for(body)
    handle = runtime.start(RunRequest(agent_id="a"))
    seen = []
    async for event in handle.events():
        seen.append(event.event_type)
        if event.event_type == "StageStarted":
            assert not handle.done()
            release.set()
    assert seen[-1] == "RunCompleted"
    assert "StageStarted" in seen
    assert (await handle.result()).output == "done"


async def test_runs_in_one_session_are_serialized_and_other_sessions_are_not():
    order: list[str] = []
    gates = {"s1-a": asyncio.Event(), "s1-b": asyncio.Event(), "s2-a": asyncio.Event()}

    async def body(context):
        name = context.request.input
        order.append(f"start:{name}")
        await gates[name].wait()
        order.append(f"end:{name}")
        return ExecutionOutcome.ok(name)

    runtime = runtime_for(body, serialize_sessions=True)
    first = runtime.start(RunRequest(agent_id="a", session_id="s1", input="s1-a"))
    second = runtime.start(RunRequest(agent_id="a", session_id="s1", input="s1-b"))
    other = runtime.start(RunRequest(agent_id="a", session_id="s2", input="s2-a"))
    await asyncio.sleep(0.05)
    assert "start:s1-a" in order and "start:s2-a" in order
    assert "start:s1-b" not in order
    gates["s2-a"].set()
    gates["s1-a"].set()
    await first.result()
    await asyncio.sleep(0.05)
    assert "start:s1-b" in order
    gates["s1-b"].set()
    second_result = await second.result()
    await other.result()
    assert "RunQueued" in [e.event_type for e in second_result.events]


async def test_cancel_before_commit_prevents_the_commit():
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    committed = []
    entered = threading.Event()

    def work(control):
        entered.set()
        while not control.should_abort():
            time.sleep(0.01)
        if control.begin_commit():
            committed.append(True)
        control.raise_if_cancelled()

    async def body(context):
        control = get_run_control(context)
        await control.to_thread(work, control)
        return ExecutionOutcome.ok()

    runtime = runtime_for(body, blocking_executor=pool)
    handle = runtime.start(RunRequest(agent_id="a"))
    await asyncio.to_thread(entered.wait)
    handle.cancel("client_disconnected")
    result = await handle.result()
    await handle.wait_settled()
    assert result.status is RunStatus.CANCELLED
    assert result.committed is False
    assert committed == []
    pool.shutdown()


async def test_cancel_after_commit_completes_the_run_and_reports_a_warning():
    started_commit = asyncio.Event()
    finish = asyncio.Event()

    async def body(context):
        control = get_run_control(context)
        assert control.begin_commit()
        started_commit.set()
        await finish.wait()
        control.mark_committed()
        return ExecutionOutcome.ok("kept")

    runtime = runtime_for(body)
    handle = runtime.start(RunRequest(agent_id="a"))
    await started_commit.wait()
    handle.cancel("client_disconnected")
    finish.set()
    result = await handle.result()
    assert result.status is RunStatus.SUCCEEDED
    assert result.committed is True
    assert result.output == "kept"
    assert [w.category for w in result.warnings] == ["cancel_after_commit"]


async def test_deadline_before_commit_times_out_and_blocks_the_late_commit():
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    attempts: list[bool] = []

    def work(control):
        time.sleep(0.2)
        attempts.append(control.begin_commit())

    async def body(context):
        await get_run_control(context).to_thread(work, get_run_control(context))
        return ExecutionOutcome.ok()

    runtime = runtime_for(body, blocking_executor=pool)
    handle = runtime.start(RunRequest(agent_id="a", constraints={"timeout_seconds": 0.05}))
    result = await handle.result()
    assert result.status is RunStatus.TIMED_OUT
    await handle.wait_settled()
    assert attempts == [False]
    pool.shutdown()


async def test_deadline_after_commit_waits_for_the_commit_and_warns():
    async def body(context):
        control = get_run_control(context)
        control.begin_commit()
        await asyncio.sleep(0.15)
        control.mark_committed()
        return ExecutionOutcome.ok("durable")

    runtime = runtime_for(body)
    result = await runtime.run(RunRequest(agent_id="a", constraints={"timeout_seconds": 0.05}))
    assert result.status is RunStatus.SUCCEEDED
    assert result.output == "durable"
    assert [w.category for w in result.warnings] == ["timeout_after_commit"]


async def test_budget_overrun_reported_after_commit_is_a_warning_not_a_failure():
    async def body(context):
        get_run_control(context).begin_commit()
        return ExecutionOutcome.ok(usage=UsageRecord(model_calls=5))

    runtime = runtime_for(body)
    result = await runtime.run(RunRequest(agent_id="a", constraints={"max_model_calls": 2}))
    assert result.status is RunStatus.SUCCEEDED
    assert result.committed
    assert result.warnings[0].category == "budget_exceeded"


async def test_post_run_policy_denial_after_commit_is_a_warning():
    class DenyComplete:
        async def evaluate(self, *, action, context, metadata=None):
            if action == "complete":
                return PolicyDecision.deny(action=action, policy_id="p", reason="late")
            return PolicyDecision.allow(action=action)

    async def body(context):
        get_run_control(context).begin_commit()
        return ExecutionOutcome.ok()

    runtime = runtime_for(body, policy_gate=DenyComplete())
    result = await runtime.run(RunRequest(agent_id="a"))
    assert result.status is RunStatus.SUCCEEDED
    assert result.warnings[0].category == "policy_denied"


async def test_session_stays_locked_until_a_cancelled_runs_worker_finishes():
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=2)
    release_worker = threading.Event()
    timeline: list[str] = []

    def slow_worker():
        release_worker.wait(2)
        timeline.append("worker_done")

    async def first_body(context):
        await get_run_control(context).to_thread(slow_worker)
        return ExecutionOutcome.ok()

    async def second_body(context):
        timeline.append("second_started")
        return ExecutionOutcome.ok()

    resolver = FakeAgentResolver({"first": FnExecutor(first_body), "second": FnExecutor(second_body)})
    runtime = AgentRuntime(agent_resolver=resolver, serialize_sessions=True, blocking_executor=pool)
    first = runtime.start(RunRequest(agent_id="first", session_id="s"))
    await asyncio.sleep(0.05)
    first.cancel()
    assert (await first.result()).status is RunStatus.CANCELLED
    second = runtime.start(RunRequest(agent_id="second", session_id="s"))
    await asyncio.sleep(0.1)
    assert timeline == []
    release_worker.set()
    await second.result()
    assert timeline == ["worker_done", "second_started"]
    pool.shutdown()


async def test_worker_can_call_async_code_on_the_run_loop_and_observes_cancellation():
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    outcome: dict[str, object] = {}

    async def quick():
        assert current_run_control() is not None
        return 41

    async def never():
        await asyncio.sleep(10)

    def work():
        control = current_run_control()
        outcome["quick"] = control.run_coroutine(quick()) + 1
        try:
            control.run_coroutine(never())
        except RunCancelledError as exc:
            outcome["cancelled"] = exc.reason

    async def body(context):
        await get_run_control(context).to_thread(work)
        return ExecutionOutcome.ok()

    runtime = runtime_for(body, blocking_executor=pool)
    handle = runtime.start(RunRequest(agent_id="a"))
    await asyncio.sleep(0.1)
    handle.cancel("stop")
    await handle.result()
    await handle.wait_settled()
    assert outcome == {"quick": 42, "cancelled": "stop"}
    pool.shutdown()


async def test_aclose_cancels_active_runs_and_waits_for_them():
    async def body(context):
        await context.cancellation_token.wait()
        get_run_control(context).raise_if_cancelled()
        return ExecutionOutcome.ok()

    runtime = runtime_for(body)
    handle = runtime.start(RunRequest(agent_id="a"))
    await asyncio.sleep(0.01)
    assert await runtime.aclose(timeout=1.0)
    assert (await handle.result()).status is RunStatus.CANCELLED
    assert runtime.active_runs() == []
