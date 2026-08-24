"""Tests for the Echo Agent (AR-017): basic runtime execution, agent
registry, and model invocation, all exercised together through a real
``AgentRuntime``."""

from __future__ import annotations

import pytest

from agent_runtime.agents import AgentRegistry
from agent_runtime.contracts import RunRequest, RunStatus
from agent_runtime.kernel import AgentNotFoundError, AgentRuntime, InMemoryEventPublisher
from agent_runtime.models import FakeModelProvider
from agent_runtime.reference_agents import make_echo_agent


def _build_runtime(*, response_prefix: str = "") -> tuple[AgentRuntime, InMemoryEventPublisher]:
    events = InMemoryEventPublisher()
    registry = AgentRegistry()
    registry.register(make_echo_agent(model=FakeModelProvider(response_prefix=response_prefix)))
    return AgentRuntime(agent_resolver=registry, event_publisher=events), events


@pytest.mark.asyncio
async def test_basic_runtime_execution_succeeds():
    runtime, _ = _build_runtime()
    result = await runtime.run(RunRequest(agent_id="echo-agent", input="hello"))
    assert result.status == RunStatus.SUCCEEDED


@pytest.mark.asyncio
async def test_model_invocation_actually_happened_not_a_stub():
    """The FakeModelProvider deterministically prefixes its reply -- if the
    output carries that prefix, the executor genuinely called
    ``model.generate()`` rather than fabricating its own response."""
    runtime, _ = _build_runtime(response_prefix="echo: ")
    result = await runtime.run(RunRequest(agent_id="echo-agent", input="hello world"))
    assert result.output == "echo: hello world"
    assert result.usage.model_calls == 1
    assert result.usage.prompt_tokens > 0
    assert result.usage.completion_tokens > 0


@pytest.mark.asyncio
async def test_agent_registry_resolves_the_registered_echo_agent():
    events = InMemoryEventPublisher()
    registry = AgentRegistry()
    registry.register(make_echo_agent(agent_id="my-echo", model=FakeModelProvider()))
    runtime = AgentRuntime(agent_resolver=registry, event_publisher=events)

    result = await runtime.run(RunRequest(agent_id="my-echo", input="via registry"))
    assert result.status == RunStatus.SUCCEEDED
    assert result.output == "via registry"


@pytest.mark.asyncio
async def test_agent_registry_reports_unregistered_agent_as_a_failed_run():
    runtime, _ = _build_runtime()
    result = await runtime.run(RunRequest(agent_id="never-registered", input="x"))
    assert result.status == RunStatus.FAILED
    assert result.errors[0].category == "agent_not_found"


def test_agent_registry_raises_agent_not_found_for_direct_resolve():
    registry = AgentRegistry()
    registry.register(make_echo_agent(model=FakeModelProvider()))
    with pytest.raises(AgentNotFoundError):
        registry.get("does-not-exist")


@pytest.mark.asyncio
async def test_full_run_lifecycle_emits_start_and_completion_events():
    runtime, events = _build_runtime()
    await runtime.run(RunRequest(run_id="run-echo-1", agent_id="echo-agent", input="hi"))
    event_types = [event.event_type for event in events.events]
    assert event_types[0] == "RunStarted"
    assert event_types[-1] == "RunCompleted"
    assert all(event.run_id == "run-echo-1" for event in events.events)
