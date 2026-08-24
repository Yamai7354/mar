"""Integration: EventBus, AgentRegistry, and AgentRuntime composed together —
multiple, independently-filtered subscribers observe one real run's full
lifecycle without the kernel or bus knowing what any of them do with it.
"""

from agent_runtime.agents import AgentDefinition, AgentRegistry
from agent_runtime.contracts import RunRequest, RunStatus, RuntimeEvent
from agent_runtime.events import EventBus, EventType
from agent_runtime.kernel import AgentRuntime, ExecutionOutcome


class EchoExecutor:
    async def execute(self, context):
        return ExecutionOutcome.ok(output=context.request.input)


async def test_multiple_subscribers_observe_one_runs_full_lifecycle_independently():
    bus = EventBus()
    all_events: list[RuntimeEvent] = []
    policy_events: list[RuntimeEvent] = []
    bus.subscribe(all_events.append)
    bus.subscribe(policy_events.append, event_types={EventType.POLICY_EVALUATED})

    registry = AgentRegistry()
    registry.register(AgentDefinition(id="echo-agent", execution_strategy=EchoExecutor()))
    runtime = AgentRuntime(agent_resolver=registry, event_publisher=bus)

    result = await runtime.run(RunRequest(agent_id="echo-agent", input={"text": "hi"}))

    assert result.status is RunStatus.SUCCEEDED
    assert [e.event_type for e in all_events] == [
        "RunStarted",
        "PolicyEvaluated",
        "PolicyEvaluated",
        "RunCompleted",
    ]
    # the filtered subscriber saw only what it asked for, independent of the unfiltered one
    assert [e.event_type for e in policy_events] == ["PolicyEvaluated", "PolicyEvaluated"]
    # what the bus delivered matches exactly what ended up on the RunResult
    assert [e.event_type for e in all_events] == [e.event_type for e in result.events]


async def test_a_broken_subscriber_does_not_affect_the_run_or_other_subscribers():
    bus = EventBus()
    healthy: list[RuntimeEvent] = []

    def broken(event: RuntimeEvent) -> None:
        raise RuntimeError("audit sink unreachable")

    bus.subscribe(broken)
    bus.subscribe(healthy.append)

    registry = AgentRegistry()
    registry.register(AgentDefinition(id="echo-agent", execution_strategy=EchoExecutor()))
    runtime = AgentRuntime(agent_resolver=registry, event_publisher=bus)

    result = await runtime.run(RunRequest(agent_id="echo-agent", input=1))

    assert result.status is RunStatus.SUCCEEDED  # the run itself never sees the subscriber's exception
    assert len(healthy) == len(result.events)  # the healthy subscriber still got everything
