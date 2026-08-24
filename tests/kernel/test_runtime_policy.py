from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime

from doubles import DenyingPolicyGate, EchoExecutor, FakeAgentResolver


async def test_pre_run_policy_denial_short_circuits_before_agent_resolution():
    resolved_calls: list[str] = []

    class TrackingResolver(FakeAgentResolver):
        async def resolve(self, agent_id: str):
            resolved_calls.append(agent_id)
            return await super().resolve(agent_id)

    runtime = AgentRuntime(
        agent_resolver=TrackingResolver({"echo-agent": EchoExecutor()}),
        policy_gate=DenyingPolicyGate(deny_action="run"),
    )

    result = await runtime.run(RunRequest(agent_id="echo-agent"))

    assert result.status is RunStatus.FAILED
    assert result.errors[0].category == "policy_denied"
    assert result.errors[0].metadata["stage"] == "pre_run"
    assert resolved_calls == []  # never got far enough to resolve the agent
    assert [e.event_type for e in result.events] == ["RunStarted", "PolicyEvaluated", "RunFailed"]


async def test_post_run_policy_denial_turns_a_successful_outcome_into_a_failed_result():
    runtime = AgentRuntime(
        agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}),
        policy_gate=DenyingPolicyGate(deny_action="complete"),
    )

    result = await runtime.run(RunRequest(agent_id="echo-agent", input={"x": 1}))

    assert result.status is RunStatus.FAILED
    assert result.errors[-1].category == "policy_denied"
    assert result.errors[-1].metadata["stage"] == "post_run"
    assert "RunCompleted" not in [e.event_type for e in result.events]


async def test_default_policy_gate_allows_everything():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}))
    result = await runtime.run(RunRequest(agent_id="echo-agent"))
    assert result.status is RunStatus.SUCCEEDED
