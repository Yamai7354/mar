from agent_runtime.contracts import RunRequest
from agent_runtime.kernel import AgentRuntime, InMemoryEventPublisher

from doubles import EchoExecutor, FakeAgentResolver


async def test_stream_yields_the_same_events_run_would_publish():
    publisher = InMemoryEventPublisher()
    runtime = AgentRuntime(
        agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}),
        event_publisher=publisher,
    )
    request = RunRequest(agent_id="echo-agent", input={"x": 1})

    streamed = [event async for event in runtime.stream(request)]

    assert [e.event_type for e in streamed] == [
        "RunStarted",
        "PolicyEvaluated",
        "PolicyEvaluated",
        "RunCompleted",
    ]
    assert streamed == publisher.events
    assert all(event.run_id == request.run_id for event in streamed)


async def test_stream_and_run_share_the_same_execution_path():
    # Same request shape run through run() vs stream() on separate kernel
    # instances should produce an identical event-type sequence, since both
    # are driven by the same internal _execute generator (project rule 7).
    run_runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}))
    run_result = await run_runtime.run(RunRequest(agent_id="echo-agent", input={"x": 1}))

    stream_runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}))
    streamed = [
        event async for event in stream_runtime.stream(RunRequest(agent_id="echo-agent", input={"x": 1}))
    ]

    assert [e.event_type for e in run_result.events] == [e.event_type for e in streamed]
