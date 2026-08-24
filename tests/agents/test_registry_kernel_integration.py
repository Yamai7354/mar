"""Integration: AgentRegistry satisfies the kernel's AgentResolver protocol,
and one AgentRuntime can serve multiple, independently configured agents —
including one registered after the runtime was already constructed. These
are AR-003's headline acceptance criteria: "multiple agents can use the
same runtime" and "agent configuration changes do not require runtime
modifications."
"""

from agent_runtime.agents import AgentDefinition, AgentRegistry
from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.kernel import AgentResolver, AgentRuntime

from agent_doubles import EchoExecutor, UppercaseExecutor


def test_agent_registry_satisfies_the_kernel_agent_resolver_protocol():
    assert isinstance(AgentRegistry(), AgentResolver)


async def test_one_runtime_serves_multiple_independently_configured_agents():
    registry = AgentRegistry()
    registry.register(AgentDefinition(id="echo-agent", execution_strategy=EchoExecutor()))
    registry.register(
        AgentDefinition(
            id="shout-agent",
            execution_strategy=UppercaseExecutor(),
            model="local-model",
            tools=["clock"],
            policies=["tool_permissions"],
        )
    )
    runtime = AgentRuntime(agent_resolver=registry)

    echo_result = await runtime.run(RunRequest(agent_id="echo-agent", input="hello"))
    shout_result = await runtime.run(RunRequest(agent_id="shout-agent", input="hello"))

    assert echo_result.status is RunStatus.SUCCEEDED
    assert echo_result.output == "hello"
    assert shout_result.status is RunStatus.SUCCEEDED
    assert shout_result.output == "HELLO"


async def test_registering_a_new_agent_after_runtime_construction_needs_no_runtime_changes():
    registry = AgentRegistry()
    runtime = AgentRuntime(agent_resolver=registry)  # constructed before any agent exists

    registry.register(AgentDefinition(id="late-agent", execution_strategy=EchoExecutor()))

    result = await runtime.run(RunRequest(agent_id="late-agent", input={"ok": True}))

    assert result.status is RunStatus.SUCCEEDED
    assert result.output == {"ok": True}


async def test_unregistered_agent_id_produces_a_failed_result_via_the_kernel():
    runtime = AgentRuntime(agent_resolver=AgentRegistry())

    result = await runtime.run(RunRequest(agent_id="ghost-agent"))

    assert result.status is RunStatus.FAILED
    assert result.errors[0].category == "agent_not_found"
