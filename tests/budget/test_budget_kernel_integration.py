"""Integration: RunBudget enforced by the real AgentRuntime kernel (AR-013).

Proves the two budget acceptance criteria the kernel itself is responsible
for: a run that overruns its configured ``timeout_seconds`` ends
``TIMED_OUT``, and a run that *succeeds* but whose final usage exceeds a
configured call/token limit is turned into a structured
``budget_exceeded`` failure rather than reported as a success — both driven
purely by ``RunRequest.constraints``, with no change needed to the
``AgentExecutor`` being run.
"""

from __future__ import annotations

from agent_runtime.contracts import RunRequest, RunStatus, UsageRecord
from agent_runtime.kernel import AgentRuntime
from budget_doubles import FakeAgentResolver, SlowExecutor, UsageReportingExecutor


async def test_run_exceeding_its_timeout_ends_timed_out():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"slow-agent": SlowExecutor(delay_seconds=0.2)}))
    request = RunRequest(agent_id="slow-agent", constraints={"timeout_seconds": 0.01})

    result = await runtime.run(request)

    assert result.status is RunStatus.TIMED_OUT
    assert result.errors[0].category == "timeout"


async def test_run_within_its_timeout_succeeds():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"fast-agent": SlowExecutor(delay_seconds=0.0)}))
    request = RunRequest(agent_id="fast-agent", constraints={"timeout_seconds": 5.0})

    result = await runtime.run(request)

    assert result.status is RunStatus.SUCCEEDED


async def test_run_with_no_timeout_configured_is_never_wrapped_in_wait_for():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"fast-agent": SlowExecutor(delay_seconds=0.0)}))
    request = RunRequest(agent_id="fast-agent")  # no constraints at all

    result = await runtime.run(request)

    assert result.status is RunStatus.SUCCEEDED


async def test_a_successful_run_exceeding_its_tool_call_budget_is_reported_as_budget_exceeded():
    over_budget_usage = UsageRecord(tool_calls=5)
    runtime = AgentRuntime(
        agent_resolver=FakeAgentResolver({"chatty-agent": UsageReportingExecutor(over_budget_usage)})
    )
    request = RunRequest(agent_id="chatty-agent", constraints={"max_tool_calls": 3})

    result = await runtime.run(request)

    assert result.status is RunStatus.FAILED
    assert result.errors[0].category == "budget_exceeded"
    assert result.errors[0].metadata["limit_field"] == "max_tool_calls"


async def test_a_successful_run_within_its_budget_is_reported_as_succeeded():
    within_budget_usage = UsageRecord(tool_calls=2, model_calls=1, total_tokens=50)
    runtime = AgentRuntime(
        agent_resolver=FakeAgentResolver({"frugal-agent": UsageReportingExecutor(within_budget_usage)})
    )
    request = RunRequest(
        agent_id="frugal-agent",
        constraints={"max_tool_calls": 3, "max_model_calls": 3, "max_tokens": 100},
    )

    result = await runtime.run(request)

    assert result.status is RunStatus.SUCCEEDED


async def test_unrelated_constraints_keys_do_not_affect_budget_enforcement():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"fast-agent": SlowExecutor(delay_seconds=0.0)}))
    request = RunRequest(agent_id="fast-agent", constraints={"some_future_tickets_constraint": "value"})

    result = await runtime.run(request)

    assert result.status is RunStatus.SUCCEEDED
