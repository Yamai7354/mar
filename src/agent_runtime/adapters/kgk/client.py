"""``KGKClient`` — the minimal shape this adapter needs from KGK (AR-010).

Important: this runtime has no dependency on, and no first-hand knowledge
of, any real ``kgk`` Python package's actual API. "KGK is external, never
copied in" — so rather than importing a concrete KGK client class,
``KGKMemoryAdapter`` (``adapter.py``) depends on this small ``Protocol``
instead, satisfied by whatever object the consuming project (e.g. Mina
Next) constructs from KGK's real SDK. ``query``/``ingest`` below are a
deliberately minimal, illustrative placeholder shape — just enough to
translate ``agent_runtime.memory``'s ``MemoryQuery``/``MemoryCandidate``
(AR-009) into *some* call and get *some* structured result back. Reconcile
this Protocol with KGK's actual client API at integration time; nothing
else in this runtime assumes any particular method names or return shapes
beyond what's declared here.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class KGKClient(Protocol):
    """Whatever narrow slice of KGK's real API this adapter needs.

    Both methods return plain ``dict``s (one dict = one KGK record) rather
    than any KGK-specific type, so this Protocol — and everything that
    depends on it — stays expressible without importing KGK at all.
    """

    async def query(self, *, text: str | None, top_k: int, filters: dict[str, Any]) -> list[dict[str, Any]]: ...

    async def ingest(self, *, content: Any, metadata: dict[str, Any]) -> dict[str, Any]: ...
