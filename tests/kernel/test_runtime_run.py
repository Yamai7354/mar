from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime

from doubles import EchoExecutor, FakeAgentResolver


async def test_happy_path_run_returns_succeeded_result():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}))
    request = RunRequest(agent_id="echo-agent", input={"text": "hello"})

    result = await runtime.run(request)

    assert result.status is RunStatus.SUCCEEDED
    assert result.output == {"text": "hello"}
    assert result.run_id == request.run_id
    assert result.agent_id == "echo-agent"
    assert result.errors == []
    assert [e.event_type for e in result.events] == [
        "RunStarted",
        "PolicyEvaluated",
        "PolicyEvaluated",
        "RunCompleted",
    ]


async def test_result_events_all_carry_the_run_id():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}))
    request = RunRequest(agent_id="echo-agent")

    result = await runtime.run(request)

    assert all(event.run_id == request.run_id for event in result.events)
    assert all(event.parent_run_id is None for event in result.events)


async def test_child_run_result_carries_parent_run_id_through_events_and_result():
    parent_request = RunRequest(agent_id="planner-agent")
    child_request = parent_request.child_request(agent_id="echo-agent", input={"topic": "x"})

    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}))
    result = await runtime.run(child_request)

    assert result.parent_run_id == parent_request.run_id
    assert all(event.parent_run_id == parent_request.run_id for event in result.events)
