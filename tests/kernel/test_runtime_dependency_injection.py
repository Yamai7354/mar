"""Acceptance criteria: kernel components are dependency-injected, and the
kernel can operate using test doubles only (no real model/DB/tool/KGK access).
"""

from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.kernel import AgentResolver, AgentRuntime

from doubles import DenyingPolicyGate, EchoExecutor, FakeAgentResolver


def test_fake_resolver_structurally_satisfies_the_agent_resolver_protocol():
    assert isinstance(FakeAgentResolver({}), AgentResolver)


async def test_kernel_runs_with_only_a_resolver_injected_defaults_fill_the_rest():
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}))
    result = await runtime.run(RunRequest(agent_id="echo-agent"))
    assert result.status is RunStatus.SUCCEEDED


async def test_kernel_runs_entirely_off_in_repo_test_doubles():
    # Every collaborator here is a fake/stub defined in this test suite —
    # nothing here reaches a real model, database, network, or KGK.
    runtime = AgentRuntime(
        agent_resolver=FakeAgentResolver({"echo-agent": EchoExecutor()}),
        policy_gate=DenyingPolicyGate(deny_action="an-action-nobody-uses"),
    )
    result = await runtime.run(RunRequest(agent_id="echo-agent", input=42))
    assert result.status is RunStatus.SUCCEEDED
    assert result.output == 42
