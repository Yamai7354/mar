"""Shared test doubles for memory tests.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``memory_doubles`` (not ``doubles``) per
this repo's established convention: every ``tests/<subpkg>/`` doubles
module needs a unique bare module name, since pytest's default "prepend"
import mode collides same-named modules across directories.
"""

from __future__ import annotations

from agent_runtime.contracts import RunContext, RunRequest


def make_context(*, run_id: str = "run-1", agent_id: str = "agent-1") -> RunContext:
    request = RunRequest(run_id=run_id, agent_id=agent_id, input={})
    return RunContext.from_request(request)


class RecordingEventPublisher:
    def __init__(self) -> None:
        self.events: list = []

    def publish(self, event) -> None:
        self.events.append(event)
