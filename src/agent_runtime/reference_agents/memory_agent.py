"""Memory Agent — the reference agent exercising the memory subsystem (AR-017).

Proves retrieval, explicit memory proposal, and memory commit, all through
``MemoryGateway`` (AR-009) rather than touching a ``MemoryProvider``
directly -- so every action this executor performs is observable via the
``MemoryRetrieved``/``MemoryProposed``/``MemoryCommitted`` events the
gateway publishes. ``propose`` and ``commit`` are kept as genuinely separate
actions here, matching the gateway's own split (project rule 13: runtime
events are not automatically memories) -- proposing something never stores
it; only an explicit ``commit`` action does.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.agents import AgentDefinition
from agent_runtime.contracts import RunContext, RunError
from agent_runtime.kernel import ExecutionOutcome
from agent_runtime.memory import MemoryCandidate, MemoryGateway, MemoryQuery

_VALID_ACTIONS = ("retrieve", "propose", "commit")


class MemoryAgentExecutor:
    """Performs one of ``retrieve`` / ``propose`` / ``commit`` against
    ``memory``, selected by ``context.request.input['action']``.

    - ``retrieve``: ``{"action": "retrieve", "query": <text>, "top_k": <int>}``
      returns the matching ``MemoryResult``s (serialized) as output.
    - ``propose``: ``{"action": "propose", "content": <any>}`` flags
      ``content`` as a candidate without storing it -- the returned proposal
      echoes back unchanged, since nothing was committed.
    - ``commit``: ``{"action": "commit", "content": <any>}`` actually stores
      ``content`` and returns the resulting stored ``MemoryResult``.
    """

    def __init__(self, *, memory: MemoryGateway) -> None:
        self._memory = memory

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        payload: dict[str, Any] = context.request.input or {}
        action = payload.get("action")

        if action == "retrieve":
            query = MemoryQuery(text=payload.get("query"), top_k=payload.get("top_k", 10))
            results = await self._memory.retrieve(query, context=context)
            return ExecutionOutcome.ok(output=[result.model_dump(mode="json") for result in results])

        if action == "propose":
            candidate = MemoryCandidate(content=payload.get("content"), source=f"{context.agent_id}-executor")
            proposed = await self._memory.propose(candidate, context=context)
            return ExecutionOutcome.ok(output=proposed.model_dump(mode="json"))

        if action == "commit":
            candidate = MemoryCandidate(content=payload.get("content"), source=f"{context.agent_id}-executor")
            result = await self._memory.commit(candidate, context=context)
            return ExecutionOutcome.ok(output=result.model_dump(mode="json"))

        return ExecutionOutcome.fail(
            [
                RunError(
                    category="invalid_input",
                    message=f"input['action'] must be one of {_VALID_ACTIONS}, got {action!r}",
                    source="memory_agent",
                )
            ]
        )


def make_memory_agent(*, agent_id: str = "memory-agent", memory: MemoryGateway, memory_id: str = "memory-provider") -> AgentDefinition:
    """Build a ready-to-register Memory Agent ``AgentDefinition`` from a ``memory`` gateway."""
    return AgentDefinition(id=agent_id, execution_strategy=MemoryAgentExecutor(memory=memory), memory=memory_id)
