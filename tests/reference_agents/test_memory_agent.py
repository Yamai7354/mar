"""Tests for the Memory Agent (AR-017): retrieval, explicit memory
proposal, and memory commit, all exercised through a real ``AgentRuntime``
and a real ``MemoryGateway`` (AR-009) -- the executor never touches a
``MemoryProvider`` directly."""

from __future__ import annotations

from agent_runtime.agents import AgentRegistry
from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime, InMemoryEventPublisher
from agent_runtime.memory import InMemoryMemoryProvider, MemoryGateway
from agent_runtime.reference_agents import make_memory_agent


def _build(*, provider: InMemoryMemoryProvider | None = None) -> tuple[AgentRuntime, InMemoryEventPublisher, InMemoryMemoryProvider]:
    events = InMemoryEventPublisher()
    provider = provider or InMemoryMemoryProvider()
    gateway = MemoryGateway(provider=provider, event_publisher=events)
    registry = AgentRegistry()
    registry.register(make_memory_agent(memory=gateway))
    runtime = AgentRuntime(agent_resolver=registry, event_publisher=events)
    return runtime, events, provider


async def test_explicit_proposal_never_stores_anything():
    runtime, events, provider = _build()

    result = await runtime.run(
        RunRequest(agent_id="memory-agent", input={"action": "propose", "content": "the sky is blue"})
    )

    assert result.status == RunStatus.SUCCEEDED
    assert result.output["content"] == "the sky is blue"
    assert len(provider) == 0  # propose is purely observational (rule 13)
    assert "MemoryProposed" in [event.event_type for event in events.events]
    assert "MemoryCommitted" not in [event.event_type for event in events.events]


async def test_commit_actually_stores_the_candidate():
    runtime, events, provider = _build()

    result = await runtime.run(
        RunRequest(agent_id="memory-agent", input={"action": "commit", "content": "the sky is blue"})
    )

    assert result.status == RunStatus.SUCCEEDED
    assert result.output["content"] == "the sky is blue"
    assert result.output["memory_id"]
    assert len(provider) == 1
    assert "MemoryCommitted" in [event.event_type for event in events.events]


async def test_retrieval_finds_a_previously_committed_memory():
    runtime, events, provider = _build()
    await runtime.run(RunRequest(agent_id="memory-agent", input={"action": "commit", "content": "the sky is blue"}))

    result = await runtime.run(
        RunRequest(agent_id="memory-agent", input={"action": "retrieve", "query": "sky blue"})
    )

    assert result.status == RunStatus.SUCCEEDED
    assert len(result.output) == 1
    assert result.output[0]["content"] == "the sky is blue"


async def test_retrieval_finds_nothing_for_a_non_matching_query():
    runtime, events, provider = _build()
    await runtime.run(RunRequest(agent_id="memory-agent", input={"action": "commit", "content": "the sky is blue"}))

    result = await runtime.run(
        RunRequest(agent_id="memory-agent", input={"action": "retrieve", "query": "unrelated topic entirely"})
    )

    assert result.status == RunStatus.SUCCEEDED
    assert result.output == []


async def test_invalid_action_is_a_clean_failure_not_a_crash():
    runtime, _, _ = _build()

    result = await runtime.run(RunRequest(agent_id="memory-agent", input={"action": "not-a-real-action"}))

    assert result.status == RunStatus.FAILED
    assert result.errors[0].category == "invalid_input"


async def test_full_run_lifecycle_propose_then_commit_then_retrieve():
    runtime, events, provider = _build()

    proposed = await runtime.run(
        RunRequest(run_id="run-propose", agent_id="memory-agent", input={"action": "propose", "content": "fact A"})
    )
    committed = await runtime.run(
        RunRequest(run_id="run-commit", agent_id="memory-agent", input={"action": "commit", "content": "fact A"})
    )
    retrieved = await runtime.run(
        RunRequest(run_id="run-retrieve", agent_id="memory-agent", input={"action": "retrieve", "query": "fact A"})
    )

    assert [proposed.status, committed.status, retrieved.status] == [RunStatus.SUCCEEDED] * 3
    assert len(provider) == 1  # only the commit actually stored anything
    assert retrieved.output[0]["content"] == "fact A"

    event_types = [event.event_type for event in events.events]
    assert event_types[0] == "RunStarted"
    assert event_types[-1] == "RunCompleted"
    assert "MemoryProposed" in event_types
    assert "MemoryCommitted" in event_types
    assert "MemoryRetrieved" in event_types
