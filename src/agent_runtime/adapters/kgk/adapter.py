"""``KGKMemoryAdapter`` — translates ``agent_runtime.memory`` <-> a ``KGKClient`` (AR-010).

The only module in this runtime that is even aware KGK exists as a concept
— everything else (``agent_runtime.memory``, ``agent_runtime.kernel``, any
``AgentExecutor``, ...) only ever sees the generic ``MemoryProvider``
protocol (AR-009); this class is what makes a ``KGKClient`` satisfy that
protocol. Translates in both directions: a ``MemoryQuery`` becomes a
``KGKClient.query(...)`` call, whose raw records become ``MemoryResult``s;
a ``MemoryCandidate`` becomes a ``KGKClient.ingest(...)`` call, whose raw
response becomes the committed ``MemoryResult``.

Deliberately takes a ``KGKClient`` by dependency injection (project rule 15)
rather than importing and constructing a real KGK client itself — this
class has zero import-time dependency on any ``kgk`` package, so it (and
the whole ``agent_runtime`` package) imports and works exactly the same
whether or not ``kgk`` is installed. The one place a real ``import kgk``
would actually happen is the optional ``connect_via_kgk_package`` factory
in this module, guarded and lazy.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from agent_runtime.adapters.kgk.client import KGKClient
from agent_runtime.adapters.kgk.errors import KGKNotInstalledError
from agent_runtime.contracts import RunContext
from agent_runtime.memory import MemoryCandidate, MemoryQuery, MemoryResult


class KGKMemoryAdapter:
    """Satisfies ``agent_runtime.memory.MemoryProvider`` by delegating to an injected ``KGKClient``."""

    def __init__(self, client: KGKClient) -> None:
        self._client = client

    async def retrieve(self, query: MemoryQuery, *, context: RunContext) -> Sequence[MemoryResult]:
        raw_records = await self._client.query(text=query.text, top_k=query.top_k, filters=query.filters)
        return tuple(self._from_kgk_record(record) for record in raw_records)

    async def commit(self, candidate: MemoryCandidate, *, context: RunContext) -> MemoryResult:
        metadata = dict(candidate.metadata)
        if candidate.source:
            metadata.setdefault("source", candidate.source)
        raw_record = await self._client.ingest(content=candidate.content, metadata=metadata)
        return self._from_kgk_record(raw_record)

    @staticmethod
    def _from_kgk_record(record: dict[str, Any]) -> MemoryResult:
        """Translate one KGK-shaped record into a ``MemoryResult``.

        Assumes a minimal ``{"id", "content", "score", "metadata"}`` dict
        convention — a placeholder shape, not KGK's confirmed real response
        format. Adjust this translation when wiring a real ``KGKClient``
        implementation in.
        """
        kwargs: dict[str, Any] = {"content": record.get("content"), "metadata": record.get("metadata", {})}
        if "id" in record:
            kwargs["memory_id"] = record["id"]
        if "score" in record:
            kwargs["score"] = record["score"]
        return MemoryResult(**kwargs)


def connect_via_kgk_package(**client_kwargs: Any) -> KGKMemoryAdapter:
    """Convenience constructor: import the real ``kgk`` package (if
    installed) and wrap it in a ``KGKMemoryAdapter``.

    This is the one place in the entire runtime that attempts ``import
    kgk`` — done lazily, inside this function body, so importing
    ``agent_runtime`` (or even ``agent_runtime.adapters.kgk`` itself) never
    requires ``kgk`` to be installed. Raises ``KGKNotInstalledError`` if
    it isn't. The ``kgk.Client(**client_kwargs)`` construction below is an
    illustrative placeholder — this runtime doesn't know KGK's actual
    package name or client constructor signature, so adjust this function
    to match KGK's real SDK before relying on it; callers who already have
    a real KGK client object should construct ``KGKMemoryAdapter`` directly
    instead of using this factory.
    """
    try:
        import kgk  # type: ignore[import-not-found]
    except ImportError as exc:
        raise KGKNotInstalledError(
            "the `kgk` package is not installed; install it, or construct "
            "KGKMemoryAdapter directly with your own KGKClient-conforming object."
        ) from exc
    client = kgk.Client(**client_kwargs)  # placeholder call — adjust to KGK's real API
    return KGKMemoryAdapter(client)
