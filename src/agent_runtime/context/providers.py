"""Built-in ``ContextProvider`` implementations (AR-008).

Ship real, working providers in the package itself rather than only in
tests — the same role ``FakeModelProvider`` (AR-005), ``make_clock_tool``
(AR-006), and the built-in policies (AR-007) play for their subsystems.
Both providers here depend on nothing but ``RunContext`` itself, so neither
reaches into memory, state, or any other not-yet-implemented subsystem.
"""

from __future__ import annotations

from collections.abc import Sequence

from agent_runtime.context.fragment import ContextFragment
from agent_runtime.context.kind import ContextKind
from agent_runtime.contracts import RunContext


class StaticContextProvider:
    """Always contributes the same fixed fragments — useful for system
    prompts, identity blurbs, or any context that doesn't vary per run."""

    def __init__(self, fragments: Sequence[ContextFragment]) -> None:
        self._fragments = tuple(fragments)

    async def provide(self, *, context: RunContext) -> Sequence[ContextFragment]:
        return self._fragments


class RequestInputContextProvider:
    """Turns the run's own request input into a single ``ContextFragment``.

    A minimal, always-available provider: every run has a ``RunRequest``, so
    this needs no other subsystem to produce something real.
    """

    def __init__(self, *, source: str = "request_input") -> None:
        self._source = source

    async def provide(self, *, context: RunContext) -> Sequence[ContextFragment]:
        return (
            ContextFragment(
                source=self._source,
                kind=ContextKind.CONVERSATION.value,
                content=context.request.input,
            ),
        )
