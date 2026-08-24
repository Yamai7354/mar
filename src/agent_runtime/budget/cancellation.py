"""``CancellationController`` — cancellation that actually propagates to children (AR-013).

AR-002's kernel already threads a bare ``asyncio.Event`` through
``RunContext`` as ``cancellation_token`` — simple and sufficient for a
single run, but with no notion of "children" at all, which is why its own
``AgentRuntime.cancel`` docstring flags real propagation as AR-013's job.

``CancellationController`` wraps that same idea without replacing it:
``token`` exposes the underlying ``asyncio.Event`` so it drops in wherever
existing code already reads ``context.cancellation_token`` (``ToolBus``,
the kernel itself) with no change to either. What it adds is ``child()``:
a derived controller whose ``is_cancelled`` is true whenever *it* has been
cancelled directly, or *any ancestor* has — checked lazily by walking the
parent chain, rather than eagerly fanning a cancellation out to every
child controller ever created (no list of children to hold onto, no
possibility of leaking references to child controllers whose runs have
long since finished). Cancelling a child never cancels its parent or
siblings — cancellation scope narrows going down, never up.

AR-014 (Parent and Child Run Execution) is expected to be this class's
main caller: deriving a child run's controller via ``.child()`` before
spawning it is how "cancel the parent, and the child run notices too"
becomes true, without the kernel needing to track child runs itself.
"""

from __future__ import annotations

import asyncio


class CancellationController:
    """A cancellation token with parent/child propagation.

    Wraps an ``asyncio.Event`` (its own, or one supplied via ``token=`` —
    e.g. the kernel's existing per-run ``asyncio.Event`` — so this can be
    layered on top of AR-002's mechanism rather than replacing it).
    """

    def __init__(
        self, *, token: asyncio.Event | None = None, parent: "CancellationController | None" = None
    ) -> None:
        self._token = token if token is not None else asyncio.Event()
        self._parent = parent

    @property
    def token(self) -> asyncio.Event:
        """The underlying ``asyncio.Event`` — the same object AR-002's kernel/``ToolBus``
        already know how to read as ``context.cancellation_token``."""
        return self._token

    def cancel(self) -> None:
        """Cancel this controller. Does not affect its parent or siblings."""
        self._token.set()

    @property
    def is_cancelled(self) -> bool:
        """True if this controller was cancelled directly, or any ancestor was."""
        return self._token.is_set() or (self._parent is not None and self._parent.is_cancelled)

    def child(self) -> "CancellationController":
        """Derive a child controller: cancelling ``self`` (or any of *its* ancestors)
        makes the child's ``is_cancelled`` true too; cancelling the child affects
        only the child."""
        return CancellationController(parent=self)
