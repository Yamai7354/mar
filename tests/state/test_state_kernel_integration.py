"""Integration: an AgentExecutor using both RuntimeState and a StateProvider,
run through a real AgentRuntime — making project rule 19 ("runtime state
and application/domain state stay separate") concrete rather than just
documented.

Two runs sharing a session_id show domain state (mood, via
InMemoryStateProvider) persisting across runs, while RuntimeState resets
every run — because the kernel builds a brand new RunContext for every
call to ``run()`` (AR-002's ``RunContext.from_request``), nothing carries
RuntimeState from one run to the next unless an application explicitly
persists and re-attaches it itself (which this test deliberately doesn't
do, to keep the two kinds of state visibly distinct).
"""

from __future__ import annotations

import asyncio

from agent_runtime.contracts import RunContext, RunRequest
from agent_runtime.kernel import AgentRuntime, ExecutionOutcome, ResolvedAgent
from agent_runtime.state import InMemoryStateProvider, get_runtime_state


class StatefulExecutor:
    """Reads/advances RuntimeState (ephemeral, this-run-only) and reads/
    writes a "mood" value through a StateProvider (persists across runs
    sharing a session)."""

    def __init__(self, state_provider: InMemoryStateProvider) -> None:
        self._state_provider = state_provider

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        runtime_state = get_runtime_state(context).advance_step().record_tool_call()

        mood_before = await self._state_provider.get("mood", context=context)
        if mood_before is None:
            mood_before = "neutral"
        mood_after = "curious" if mood_before == "neutral" else "engaged"
        await self._state_provider.set("mood", mood_after, context=context)

        return ExecutionOutcome.ok(
            output={
                "step": runtime_state.step,
                "tool_call_count": runtime_state.tool_call_count,
                "mood_before": mood_before,
                "mood_after": mood_after,
            }
        )


class SingleAgentResolver:
    def __init__(self, agent_id: str, executor) -> None:
        self._agent_id = agent_id
        self._executor = executor

    async def resolve(self, agent_id: str) -> ResolvedAgent:
        return ResolvedAgent(agent_id=agent_id, executor=self._executor)


def test_runtime_state_resets_every_run_while_domain_state_persists_across_a_session():
    state_provider = InMemoryStateProvider()
    executor = StatefulExecutor(state_provider)
    runtime = AgentRuntime(agent_resolver=SingleAgentResolver("agent-1", executor))

    first = asyncio.run(
        runtime.run(RunRequest(agent_id="agent-1", session_id="session-a", input={}))
    )
    second = asyncio.run(
        runtime.run(RunRequest(agent_id="agent-1", session_id="session-a", input={}))
    )

    # RuntimeState: identical for both runs — a fresh RunContext every time,
    # so nothing carries "step"/"tool_call_count" from one run to the next.
    assert first.output["step"] == 1
    assert second.output["step"] == 1
    assert first.output["tool_call_count"] == 1
    assert second.output["tool_call_count"] == 1

    # Domain state: mood accumulates across the two runs of the same session.
    assert first.output["mood_before"] == "neutral"
    assert first.output["mood_after"] == "curious"
    assert second.output["mood_before"] == "curious"
    assert second.output["mood_after"] == "engaged"


def test_domain_state_is_isolated_across_different_sessions():
    state_provider = InMemoryStateProvider()
    executor = StatefulExecutor(state_provider)
    runtime = AgentRuntime(agent_resolver=SingleAgentResolver("agent-1", executor))

    asyncio.run(runtime.run(RunRequest(agent_id="agent-1", session_id="session-a", input={})))
    other_session = asyncio.run(
        runtime.run(RunRequest(agent_id="agent-1", session_id="session-b", input={}))
    )

    assert other_session.output["mood_before"] == "neutral"
