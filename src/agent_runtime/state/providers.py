"""``InMemoryStateProvider`` — a real, dependency-free ``StateProvider`` (AR-011).

Ships in the package itself, not just tests — the same role
``FakeModelProvider``/``InMemoryMemoryProvider``/the built-in policies/
context providers play for their subsystems.

Scoped by ``context.session_id`` (falling back to ``context.run_id`` when no
session is set): domain state like "character mood" is meant to persist
*across* the several runs that make up one conversation, not reset every
single run the way ``RuntimeState`` does — session-scoping is what makes
that possible without this provider needing to know anything about what
it's storing.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext


def _scope_key(context: RunContext) -> str:
    return context.session_id or context.run_id


class InMemoryStateProvider:
    """Stores values in an in-process dict, keyed by (scope, key). Not
    persistent, not shared across processes — a real but minimal reference
    implementation."""

    def __init__(self) -> None:
        self._values: dict[tuple[str, str], Any] = {}

    async def get(self, key: str, *, context: RunContext) -> Any:
        return self._values.get((_scope_key(context), key))

    async def set(self, key: str, value: Any, *, context: RunContext) -> None:
        self._values[(_scope_key(context), key)] = value
