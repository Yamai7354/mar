"""``StateProvider`` — the seam for application/domain state (AR-011).

Project rule 19: runtime state and application/domain state stay separate.
Where ``RuntimeState`` (``runtime_state.py``) is entirely runtime-owned and
never persisted by this package, ``StateProvider`` is the opposite: the
runtime has *zero* vocabulary for what's stored behind it — no notion of
"mood" or "trust" or any other domain concept, ever. It's supplied entirely
by project-specific implementations (project rule 5: no branching on
application concepts anywhere in core runtime code), keyed by a plain
string the application defines the meaning of.

As small as ``ModelProvider``/``MemoryProvider``/``Policy`` (project rule
16): just ``get``/``set``. Unlike ``MemoryProvider`` (AR-009), there is no
``AgentDefinition`` field naming a state provider — state, especially
domain state, is more often threaded into an ``AgentExecutor`` directly by
whatever composes it than declared per-agent by id, so this ticket doesn't
add a matching registry (project rule 17: no infrastructure without a
demonstrated requirement).
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from agent_runtime.contracts import RunContext


@runtime_checkable
class StateProvider(Protocol):
    """Reads and writes a single opaque value per key. No built-in identity —
    like ``ModelProvider``, an application supplies and owns its own instance."""

    async def get(self, key: str, *, context: RunContext) -> Any: ...

    async def set(self, key: str, value: Any, *, context: RunContext) -> None: ...
