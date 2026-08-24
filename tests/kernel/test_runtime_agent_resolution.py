from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime

from doubles import FakeAgentResolver


async def test_unknown_agent_id_produces_a_failed_result_not_an_exception():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({}))

    result = await runtime.run(RunRequest(agent_id="does-not-exist"))

    assert result.status is RunStatus.FAILED
    assert result.errors[0].category == "agent_not_found"
    assert "does-not-exist" in result.errors[0].message
    assert [e.event_type for e in result.events] == ["RunStarted", "PolicyEvaluated", "RunFailed"]
