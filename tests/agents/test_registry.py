import pytest

from agent_runtime.agents import AgentDefinition, AgentRegistry, DuplicateAgentError, UnknownComponentReferenceError
from agent_runtime.kernel import AgentNotFoundError

from agent_doubles import EchoExecutor


def _definition(agent_id: str = "echo-agent", **kwargs) -> AgentDefinition:
    return AgentDefinition(id=agent_id, execution_strategy=EchoExecutor(), **kwargs)


def test_register_then_get_round_trips():
    registry = AgentRegistry()
    definition = _definition()
    registry.register(definition)

    assert registry.get("echo-agent") is definition
    assert "echo-agent" in registry
    assert len(registry) == 1


def test_get_unknown_agent_raises_agent_not_found_error():
    registry = AgentRegistry()
    with pytest.raises(AgentNotFoundError):
        registry.get("does-not-exist")


def test_duplicate_registration_raises_unless_replace():
    registry = AgentRegistry()
    registry.register(_definition())

    with pytest.raises(DuplicateAgentError):
        registry.register(_definition())

    replacement = _definition(model="local-model")
    registry.register(replacement, replace=True)
    assert registry.get("echo-agent") is replacement


def test_unregister_is_idempotent_and_removes_the_agent():
    registry = AgentRegistry()
    registry.register(_definition())

    registry.unregister("echo-agent")
    assert "echo-agent" not in registry
    registry.unregister("echo-agent")  # no error on second call


def test_list_agents_returns_all_registered_definitions():
    registry = AgentRegistry()
    a = _definition("agent-a")
    b = _definition("agent-b")
    registry.register(a)
    registry.register(b)

    agents = registry.list_agents()
    assert len(agents) == 2
    assert {d.id for d in agents} == {"agent-a", "agent-b"}


async def test_resolve_returns_a_resolved_agent_wrapping_the_execution_strategy():
    registry = AgentRegistry()
    definition = _definition()
    registry.register(definition)

    resolved = await registry.resolve("echo-agent")

    assert resolved.agent_id == "echo-agent"
    assert resolved.executor is definition.execution_strategy


async def test_resolve_unknown_agent_raises_agent_not_found_error():
    registry = AgentRegistry()
    with pytest.raises(AgentNotFoundError):
        await registry.resolve("does-not-exist")


def test_known_tools_catalog_rejects_unknown_tool_reference():
    registry = AgentRegistry(known_tools={"clock", "calendar"})
    with pytest.raises(UnknownComponentReferenceError) as exc_info:
        registry.register(_definition(tools=["clock", "web_search"]))

    assert exc_info.value.agent_id == "echo-agent"
    assert exc_info.value.component_kind == "tools"
    assert exc_info.value.unknown_refs == ("web_search",)


def test_known_tools_catalog_accepts_known_tool_reference():
    registry = AgentRegistry(known_tools={"clock", "calendar"})
    registry.register(_definition(tools=["clock"]))
    assert "echo-agent" in registry


def test_no_catalog_supplied_means_references_of_that_kind_are_unchecked():
    registry = AgentRegistry()  # no known_tools catalog at all
    registry.register(_definition(tools=["anything_goes"]))
    assert "echo-agent" in registry


def test_multiple_component_catalogs_are_each_enforced_independently():
    registry = AgentRegistry(known_models={"local-model"}, known_policies={"tool_permissions"})
    registry.register(_definition(model="local-model", policies=["tool_permissions"]))

    with pytest.raises(UnknownComponentReferenceError) as exc_info:
        registry.register(_definition("other-agent", model="unknown-model"))
    assert exc_info.value.component_kind == "model"
