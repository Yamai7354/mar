"""Shared test doubles for hooks tests.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``hook_doubles`` (not ``doubles``) per this
repo's established convention: every ``tests/<subpkg>/`` doubles module
needs a unique bare module name, since pytest's default "prepend" import
mode collides same-named modules across directories.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext, RunRequest
from agent_runtime.hooks.types import HookPoint


def make_context(*, run_id: str = "run-1", agent_id: str = "agent-1") -> RunContext:
    request = RunRequest(run_id=run_id, agent_id=agent_id, input={})
    return RunContext.from_request(request)


class CountingHook:
    """Records every call it receives. Never raises."""

    def __init__(self) -> None:
        self.calls: list[tuple[HookPoint, RunContext, dict[str, Any]]] = []

    async def __call__(self, *, point: HookPoint, context: RunContext, payload: dict[str, Any]) -> None:
        self.calls.append((point, context, payload))


class FailingHook:
    """Always raises, so tests can prove a later hook still runs and the
    exception is reported rather than propagated."""

    def __init__(self, message: str = "hook failure") -> None:
        self.message = message
        self.calls = 0

    async def __call__(self, *, point: HookPoint, context: RunContext, payload: dict[str, Any]) -> None:
        self.calls += 1
        raise RuntimeError(self.message)
