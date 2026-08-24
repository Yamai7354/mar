"""Shared test doubles for context tests.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``context_doubles`` (not ``doubles``) per
this repo's established convention: every ``tests/<subpkg>/`` doubles
module needs a unique bare module name, since pytest's default "prepend"
import mode collides same-named modules across directories.
"""

from __future__ import annotations

from collections.abc import Sequence

from agent_runtime.context import ContextFragment
from agent_runtime.contracts import RunContext, RunRequest


def make_context(*, run_id: str = "run-1", agent_id: str = "agent-1", input: object = None) -> RunContext:
    request = RunRequest(run_id=run_id, agent_id=agent_id, input=input)
    return RunContext.from_request(request)


class RecordingEventPublisher:
    def __init__(self) -> None:
        self.events: list = []

    def publish(self, event) -> None:
        self.events.append(event)


class CountingProvider:
    """Records every call and returns one fragment per call, so tests can
    prove call order and count."""

    def __init__(self, name: str, *, priority: int = 0):
        self._name = name
        self._priority = priority
        self.calls = 0

    async def provide(self, *, context: RunContext) -> Sequence[ContextFragment]:
        self.calls += 1
        return (ContextFragment(source=self._name, kind="test", content=self._name, priority=self._priority),)


class FailingProvider:
    def __init__(self, exc: Exception | None = None) -> None:
        self._exc = exc or RuntimeError("provider exploded")

    async def provide(self, *, context: RunContext) -> Sequence[ContextFragment]:
        raise self._exc
