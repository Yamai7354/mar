"""Integration: a ModelRegistry's known ids feed AgentRegistry's known_models
catalog (AR-003), so a typo'd AgentDefinition.model reference fails clearly
at agent-registration time instead of silently at first use.
"""

import pytest

from agent_runtime.agents import AgentDefinition, AgentRegistry, UnknownComponentReferenceError
from agent_runtime.contracts import RunContext
from agent_runtime.kernel import ExecutionOutcome
from agent_runtime.models import FakeModelProvider, ModelRegistry


class NoopExecutor:
    async def execute(self, context: RunContext) -> ExecutionOutcome:
        return ExecutionOutcome.ok(output=None)


def test_agent_registry_validates_model_references_against_a_model_registry():
    model_registry = ModelRegistry()
    model_registry.register("local-model", FakeModelProvider())

    agent_registry = AgentRegistry(known_models=model_registry.list_model_ids())
    agent_registry.register(
        AgentDefinition(id="example-agent", execution_strategy=NoopExecutor(), model="local-model")
    )
    assert "example-agent" in agent_registry

    with pytest.raises(UnknownComponentReferenceError):
        agent_registry.register(
            AgentDefinition(id="other-agent", execution_strategy=NoopExecutor(), model="typo-model")
        )
