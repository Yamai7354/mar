import dataclasses

import pytest

from agent_runtime.agents import AgentDefinition, InvalidAgentDefinitionError

from agent_doubles import EchoExecutor, NotAnExecutor


def test_minimal_definition_defaults():
    definition = AgentDefinition(id="echo-agent", execution_strategy=EchoExecutor())

    assert definition.id == "echo-agent"
    assert definition.model is None
    assert definition.memory is None
    assert definition.tools == ()
    assert definition.policies == ()
    assert definition.hooks == ()
    assert definition.context_providers == ()
    assert definition.capabilities == ()
    assert definition.metadata == {}


def test_full_definition_matches_ticket_example_shape():
    definition = AgentDefinition(
        id="example-agent",
        execution_strategy=EchoExecutor(),
        model="local-model",
        memory="kgk",
        tools=["clock"],
        policies=["tool_permissions"],
    )

    assert definition.model == "local-model"
    assert definition.memory == "kgk"
    assert definition.tools == ("clock",)
    assert definition.policies == ("tool_permissions",)


def test_list_inputs_are_normalized_to_tuples():
    definition = AgentDefinition(
        id="echo-agent",
        execution_strategy=EchoExecutor(),
        tools=["clock", "calendar"],
        capabilities=["memory.read"],
    )
    assert isinstance(definition.tools, tuple)
    assert isinstance(definition.capabilities, tuple)


def test_empty_id_is_rejected():
    with pytest.raises(InvalidAgentDefinitionError):
        AgentDefinition(id="", execution_strategy=EchoExecutor())
    with pytest.raises(InvalidAgentDefinitionError):
        AgentDefinition(id="   ", execution_strategy=EchoExecutor())


def test_execution_strategy_must_implement_agent_executor():
    with pytest.raises(InvalidAgentDefinitionError):
        AgentDefinition(id="broken-agent", execution_strategy=NotAnExecutor())


def test_duplicate_component_references_are_rejected():
    with pytest.raises(InvalidAgentDefinitionError):
        AgentDefinition(id="echo-agent", execution_strategy=EchoExecutor(), tools=["clock", "clock"])


def test_definition_is_frozen():
    definition = AgentDefinition(id="echo-agent", execution_strategy=EchoExecutor())
    with pytest.raises(dataclasses.FrozenInstanceError):
        definition.id = "other-agent"


def test_component_references_omits_unset_model_and_memory():
    definition = AgentDefinition(id="echo-agent", execution_strategy=EchoExecutor(), tools=["clock"])
    refs = definition.component_references()
    assert "model" not in refs
    assert "memory" not in refs
    assert refs["tools"] == ("clock",)


def test_component_references_includes_model_and_memory_when_set():
    definition = AgentDefinition(
        id="example-agent", execution_strategy=EchoExecutor(), model="local-model", memory="kgk"
    )
    refs = definition.component_references()
    assert refs["model"] == ("local-model",)
    assert refs["memory"] == ("kgk",)
