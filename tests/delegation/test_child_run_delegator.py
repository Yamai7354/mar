"""Tests for ChildRunDelegator (AR-014)."""

from __future__ import annotations

from agent_runtime.contracts import RunStatus
from agent_runtime.delegation import ChildRunDelegator
from agent_runtime.kernel import AgentRuntime
from delegation_doubles import ContainmentPolicyGate, EchoExecutor, FailingOutcomeExecutor, FakeAgentResolver, make_context


async def test_successful_child_run_is_never_contained():
    resolver = FakeAgentResolver({"child-agent": EchoExecutor()})
    runtime = AgentRuntime(agent_resolver=resolver)
    delegator = ChildRunDelegator(runtime=runtime)
    parent_context = make_context(run_id="parent-1")

    outcome = await delegator.run_child(parent_context, agent_id="child-agent", input={"x": 1})

    assert outcome.result.status is RunStatus.SUCCEEDED
    assert outcome.result.output == {"x": 1}
    assert outcome.contained is False


async def test_child_run_lineage_points_at_the_parent():
    resolver = FakeAgentResolver({"child-agent": EchoExecutor()})
    runtime = AgentRuntime(agent_resolver=resolver)
    delegator = ChildRunDelegator(runtime=runtime)
    parent_context = make_context(run_id="parent-1")

    outcome = await delegator.run_child(parent_context, agent_id="child-agent")

    assert outcome.result.parent_run_id == "parent-1"
    assert outcome.result.run_id != "parent-1"


async def test_failing_child_is_contained_by_default_permissive_policy():
    resolver = FakeAgentResolver({"child-agent": FailingOutcomeExecutor()})
    runtime = AgentRuntime(agent_resolver=resolver)
    delegator = ChildRunDelegator(runtime=runtime)  # no policy_gate -> AllowAllPolicyGate

    outcome = await delegator.run_child(make_context(), agent_id="child-agent")

    assert outcome.result.status is RunStatus.FAILED
    assert outcome.contained is True
    assert outcome.failed_and_not_contained is False


async def test_failing_child_propagates_when_policy_denies_containment():
    resolver = FakeAgentResolver({"child-agent": FailingOutcomeExecutor()})
    runtime = AgentRuntime(agent_resolver=resolver)
    gate = ContainmentPolicyGate(contain=False)
    delegator = ChildRunDelegator(runtime=runtime, policy_gate=gate)

    outcome = await delegator.run_child(make_context(), agent_id="child-agent")

    assert outcome.contained is False
    assert outcome.failed_and_not_contained is True
    assert "child_run_failure" in gate.evaluated_actions


async def test_failing_child_contained_when_policy_allows_containment():
    resolver = FakeAgentResolver({"child-agent": FailingOutcomeExecutor()})
    runtime = AgentRuntime(agent_resolver=resolver)
    gate = ContainmentPolicyGate(contain=True)
    delegator = ChildRunDelegator(runtime=runtime, policy_gate=gate)

    outcome = await delegator.run_child(make_context(), agent_id="child-agent")

    assert outcome.contained is True
    assert outcome.failed_and_not_contained is False


async def test_child_run_rejected_when_max_child_runs_already_reached():
    resolver = FakeAgentResolver({"child-agent": EchoExecutor()})
    runtime = AgentRuntime(agent_resolver=resolver)
    delegator = ChildRunDelegator(runtime=runtime)
    # child_run_count starts at 0 by default (fresh RuntimeState); max_child_runs=0
    # means even the *first* child is one too many.
    parent_context = make_context(constraints={"max_child_runs": 0})

    outcome = await delegator.run_child(parent_context, agent_id="child-agent")

    assert outcome.result.status is RunStatus.FAILED
    assert outcome.result.errors[0].category == "budget_exceeded"
    assert outcome.contained is False
    assert resolver.resolved_agent_ids == []  # never even attempted


async def test_child_run_allowed_exactly_at_the_limit():
    resolver = FakeAgentResolver({"child-agent": EchoExecutor()})
    runtime = AgentRuntime(agent_resolver=resolver)
    delegator = ChildRunDelegator(runtime=runtime)
    parent_context = make_context(constraints={"max_child_runs": 1})

    outcome = await delegator.run_child(parent_context, agent_id="child-agent")

    assert outcome.result.status is RunStatus.SUCCEEDED
    assert resolver.resolved_agent_ids == ["child-agent"]


async def test_child_run_with_no_budget_configured_is_unlimited():
    resolver = FakeAgentResolver({"child-agent": EchoExecutor()})
    runtime = AgentRuntime(agent_resolver=resolver)
    delegator = ChildRunDelegator(runtime=runtime)

    outcome = await delegator.run_child(make_context(), agent_id="child-agent")

    assert outcome.result.status is RunStatus.SUCCEEDED
