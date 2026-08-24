import asyncio

from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime

from doubles import CancellationAwareExecutor, ControllablePolicyGate, EchoExecutor, FakeAgentResolver


async def test_cancel_before_start_short_circuits_with_cancelled_status():
    gate = ControllablePolicyGate()
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}), policy_gate=gate)
    request = RunRequest(agent_id="echo-agent")

    task = asyncio.create_task(runtime.run(request))
    await gate.evaluate_called.wait()  # the run is inside the pre-run policy check
    assert runtime.cancel(request.run_id) is True
    gate.release.set()  # let the (already-decided) policy evaluation return

    result = await task

    assert result.status is RunStatus.CANCELLED
    assert result.errors[0].category == "cancelled"
    assert [e.event_type for e in result.events] == ["RunStarted", "PolicyEvaluated", "RunCancelled"]


async def test_cancel_mid_execution_is_observed_cooperatively_by_the_executor():
    executor = CancellationAwareExecutor()
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"long-agent": executor}))
    request = RunRequest(agent_id="long-agent")

    task = asyncio.create_task(runtime.run(request))
    await executor.started.wait()  # the executor is now blocked on context.cancellation_token
    assert runtime.cancel(request.run_id) is True

    result = await task

    assert result.status is RunStatus.CANCELLED
    assert result.errors[0].message == "observed cancellation mid-execution"


def test_cancel_unknown_run_id_returns_false():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({}))
    assert runtime.cancel("run_never_existed") is False


async def test_cancel_after_completion_returns_false():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}))
    request = RunRequest(agent_id="echo-agent")

    await runtime.run(request)

    assert runtime.cancel(request.run_id) is False
