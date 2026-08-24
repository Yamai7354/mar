from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime

from doubles import FailingExecutor, FakeAgentResolver, ReportsFailureExecutor


async def test_executor_raising_is_captured_as_execution_error_not_propagated():
    runtime = AgentRuntime(
        agent_resolver=FakeAgentResolver({"boom-agent": FailingExecutor(ValueError("bad config"))})
    )

    result = await runtime.run(RunRequest(agent_id="boom-agent"))

    assert result.status is RunStatus.FAILED
    assert result.errors[0].category == "execution_error"
    assert "bad config" in result.errors[0].message


async def test_executor_reported_failure_is_passed_through_as_is():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"flaky-agent": ReportsFailureExecutor()}))

    result = await runtime.run(RunRequest(agent_id="flaky-agent"))

    assert result.status is RunStatus.FAILED
    assert result.errors[0].category == "domain_error"
