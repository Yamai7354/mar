"""Integration: ChildRunDelegator driving real, nested AgentRuntime.run() calls (AR-014).

Proves all four of the ticket's acceptance criteria end-to-end through a
real kernel rather than in isolation: parent/child lineage across three
levels, child-run limits enforced across multiple children spawned by one
executor, child events carrying their own originating run_id, and a failed
child's error either propagating to or being contained at the parent —
purely by an executor calling ``ChildRunDelegator.run_child``, with no
change to ``AgentRuntime`` itself beyond what AR-013 already added.
"""

from __future__ import annotations

from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.delegation import ChildRunDelegator, as_execution_outcome
from agent_runtime.kernel import AgentRuntime, ExecutionOutcome, InMemoryEventPublisher
from agent_runtime.state import get_runtime_state, with_runtime_state
from delegation_doubles import ContainmentPolicyGate, EchoExecutor, FailingOutcomeExecutor, FakeAgentResolver


class ResearcherExecutor:
    """A "middle" executor: succeeds, but first spawns its own child
    ("investigator-agent") through the same delegator -- proving nesting."""

    def __init__(self, delegator: ChildRunDelegator) -> None:
        self._delegator = delegator
        self.grandchild_run_id: str | None = None

    async def execute(self, context) -> ExecutionOutcome:
        outcome = await self._delegator.run_child(context, agent_id="investigator-agent", input="dig deeper")
        self.grandchild_run_id = outcome.result.run_id
        return ExecutionOutcome.ok(output={"investigated": outcome.result.output})


class PlannerExecutor:
    """The top-level executor: spawns a "researcher-agent" child."""

    def __init__(self, delegator: ChildRunDelegator) -> None:
        self._delegator = delegator
        self.child_run_id: str | None = None

    async def execute(self, context) -> ExecutionOutcome:
        outcome = await self._delegator.run_child(context, agent_id="researcher-agent", input="research this")
        self.child_run_id = outcome.result.run_id
        return ExecutionOutcome.ok(output=outcome.result.output)


async def test_three_level_lineage_and_per_run_event_identification():
    executors: dict[str, object] = {"investigator-agent": EchoExecutor()}
    resolver = FakeAgentResolver(executors)
    events = InMemoryEventPublisher()
    runtime = AgentRuntime(agent_resolver=resolver, event_publisher=events)
    delegator = ChildRunDelegator(runtime=runtime)

    researcher = ResearcherExecutor(delegator)
    planner = PlannerExecutor(delegator)
    executors["researcher-agent"] = researcher
    executors["planner-agent"] = planner

    top_request = RunRequest(run_id="run-001", agent_id="planner-agent", input={})
    result = await runtime.run(top_request)

    assert result.status is RunStatus.SUCCEEDED
    assert result.run_id == "run-001"
    assert result.parent_run_id is None

    child_run_id = planner.child_run_id
    grandchild_run_id = researcher.grandchild_run_id
    assert child_run_id is not None and child_run_id != "run-001"
    assert grandchild_run_id is not None and grandchild_run_id not in ("run-001", child_run_id)

    # Every event from the grandchild's own run carries the *researcher's*
    # run_id as parent -- not the top-level run's -- proving lineage nests
    # correctly rather than flattening to "everyone's parent is run-001".
    grandchild_events = [e for e in events.events if e.run_id == grandchild_run_id]
    assert grandchild_events, "expected at least one event from the grandchild run"
    assert all(e.parent_run_id == child_run_id for e in grandchild_events)

    child_events = [e for e in events.events if e.run_id == child_run_id]
    assert child_events, "expected at least one event from the child run"
    assert all(e.parent_run_id == "run-001" for e in child_events)

    top_events = [e for e in events.events if e.run_id == "run-001"]
    assert all(e.parent_run_id is None for e in top_events)


class MultiChildSpawningExecutor:
    """Spawns ``count`` children in sequence, threading RuntimeState's
    child_run_count between calls the way a real AgentExecutor must
    (ChildRunDelegator itself does not track counts -- see delegator.py)."""

    def __init__(self, delegator: ChildRunDelegator, *, child_agent_id: str, count: int) -> None:
        self._delegator = delegator
        self._child_agent_id = child_agent_id
        self._count = count

    async def execute(self, context) -> ExecutionOutcome:
        rejected = 0
        spawned = 0
        for _ in range(self._count):
            outcome = await self._delegator.run_child(context, agent_id=self._child_agent_id)
            if outcome.result.status is RunStatus.SUCCEEDED:
                spawned += 1
                state = get_runtime_state(context).record_child_run()
                context = with_runtime_state(context, state)
            else:
                rejected += 1
        return ExecutionOutcome.ok(output={"spawned": spawned, "rejected": rejected})


async def test_max_child_runs_enforced_across_multiple_children_from_one_executor():
    executors: dict[str, object] = {"worker-agent": EchoExecutor()}
    resolver = FakeAgentResolver(executors)
    runtime = AgentRuntime(agent_resolver=resolver)
    delegator = ChildRunDelegator(runtime=runtime)
    executors["spawner-agent"] = MultiChildSpawningExecutor(delegator, child_agent_id="worker-agent", count=3)

    request = RunRequest(agent_id="spawner-agent", input={}, constraints={"max_child_runs": 2})
    result = await runtime.run(request)

    assert result.status is RunStatus.SUCCEEDED
    assert result.output == {"spawned": 2, "rejected": 1}


class ContainmentAwarePlannerExecutor:
    """Spawns one failing child; succeeds if the failure was contained,
    otherwise propagates it as its own failure."""

    def __init__(self, delegator: ChildRunDelegator) -> None:
        self._delegator = delegator

    async def execute(self, context) -> ExecutionOutcome:
        outcome = await self._delegator.run_child(context, agent_id="flaky-child-agent")
        if outcome.failed_and_not_contained:
            return as_execution_outcome(outcome)
        return ExecutionOutcome.ok(output={"contained": outcome.contained})


async def test_child_failure_contained_by_default_permissive_policy_lets_parent_succeed():
    executors: dict[str, object] = {"flaky-child-agent": FailingOutcomeExecutor(category="domain_error")}
    resolver = FakeAgentResolver(executors)
    runtime = AgentRuntime(agent_resolver=resolver)
    delegator = ChildRunDelegator(runtime=runtime)  # default AllowAllPolicyGate -> contains
    executors["planner-agent"] = ContainmentAwarePlannerExecutor(delegator)

    result = await runtime.run(RunRequest(agent_id="planner-agent", input={}))

    assert result.status is RunStatus.SUCCEEDED
    assert result.output == {"contained": True}


async def test_child_failure_propagates_to_the_parents_own_run_result_when_policy_denies_containment():
    executors: dict[str, object] = {"flaky-child-agent": FailingOutcomeExecutor(category="domain_error")}
    resolver = FakeAgentResolver(executors)
    runtime = AgentRuntime(agent_resolver=resolver)
    delegator = ChildRunDelegator(runtime=runtime, policy_gate=ContainmentPolicyGate(contain=False))
    executors["planner-agent"] = ContainmentAwarePlannerExecutor(delegator)

    result = await runtime.run(RunRequest(agent_id="planner-agent", input={}))

    assert result.status is RunStatus.FAILED
    assert result.errors[0].category == "domain_error"
    assert result.diagnostics["failed_child_run_id"] is not None
