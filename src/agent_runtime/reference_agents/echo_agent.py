"""Echo Agent — the minimal reference agent (AR-017).

Proves basic runtime execution and model invocation with nothing else in
the way: no tools, no memory, no policy configuration beyond the kernel's
own defaults. ``EchoAgentExecutor`` sends the run's input straight to a
``ModelProvider`` (AR-005) as a single user message and returns whatever
comes back — the shortest possible path from ``RunRequest.input`` to
``RunResult.output`` that still genuinely exercises model invocation
rather than faking it inline.
"""

from __future__ import annotations

from agent_runtime.agents import AgentDefinition
from agent_runtime.contracts import RunContext
from agent_runtime.kernel import ExecutionOutcome
from agent_runtime.models import ModelMessage, ModelProvider, ModelRequest


class EchoAgentExecutor:
    """Sends ``context.request.input`` to ``model`` as a single user turn and
    returns its response content as this run's output."""

    def __init__(self, *, model: ModelProvider) -> None:
        self._model = model

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        request = ModelRequest(messages=[ModelMessage(role="user", content=context.request.input)])
        response = await self._model.generate(request)
        return ExecutionOutcome.ok(output=response.content, usage=response.usage)


def make_echo_agent(*, agent_id: str = "echo-agent", model: ModelProvider, model_id: str = "echo-model") -> AgentDefinition:
    """Build a ready-to-register Echo Agent ``AgentDefinition`` from a ``model``.

    The whole agent is defined through configuration and composition: supply
    a ``ModelProvider`` (a real backend, or AR-005's dependency-free
    ``FakeModelProvider`` for tests/demos) and get back a definition with no
    agent-specific branching anywhere in the runtime (project rule 5).
    """
    return AgentDefinition(id=agent_id, execution_strategy=EchoAgentExecutor(model=model), model=model_id)
