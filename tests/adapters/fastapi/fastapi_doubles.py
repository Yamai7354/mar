"""Shared test doubles for the FastAPI adapter's tests.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``fastapi_doubles`` (not ``doubles``) per
this repo's established convention: every ``tests/<subpkg>/`` doubles
module needs a unique bare module name, since pytest's default "prepend"
import mode collides same-named modules across directories.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from agent_runtime.adapters.fastapi import create_runtime_router
from agent_runtime.kernel import AgentNotFoundError, AgentRuntime, ExecutionOutcome, InMemoryEventPublisher, ResolvedAgent


class EchoExecutor:
    """Succeeds immediately, echoing the request's input as output."""

    async def execute(self, context) -> ExecutionOutcome:
        return ExecutionOutcome.ok(output=context.request.input)


class SlowExecutor:
    """Blocks until the kernel's cancellation token fires, then reports cancelled."""

    async def execute(self, context) -> ExecutionOutcome:
        from agent_runtime.contracts import RunError, RunStatus

        await context.cancellation_token.wait()
        return ExecutionOutcome.fail(
            [RunError(category="cancelled", message="observed cancellation", source="fake_agent")],
            status=RunStatus.CANCELLED,
        )


class FakeAgentResolver:
    def __init__(self, executors: dict[str, object]) -> None:
        self._executors = executors

    async def resolve(self, agent_id: str) -> ResolvedAgent:
        try:
            executor = self._executors[agent_id]
        except KeyError:
            raise AgentNotFoundError(agent_id) from None
        return ResolvedAgent(agent_id=agent_id, executor=executor)


def build_test_app(
    executors: dict[str, object], *, with_diagnostics: bool = True
) -> tuple[TestClient, InMemoryEventPublisher]:
    """Builds a TestClient over a fresh AgentRuntime backed by ``executors``."""
    events = InMemoryEventPublisher()
    resolver = FakeAgentResolver(executors)
    runtime = AgentRuntime(agent_resolver=resolver, event_publisher=events)
    router = create_runtime_router(runtime=runtime, event_source=events if with_diagnostics else None)
    app = FastAPI()
    app.include_router(router)
    return TestClient(app), events
