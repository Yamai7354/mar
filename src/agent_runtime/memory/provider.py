"""``MemoryProvider`` — the generic memory storage/retrieval seam (AR-009).

As small as ``ModelProvider``/``Policy``/``ContextProvider`` (project rule
16): just ``retrieve`` and ``commit``. The runtime must operate correctly
with no ``MemoryProvider`` installed at all — nothing in the kernel or any
other core subsystem calls this protocol automatically; an ``AgentExecutor``
that wants memory support resolves and calls one explicitly (matching
``AgentDefinition.memory``, AR-003). KGK-specific behavior belongs
exclusively in ``agent_runtime.adapters.kgk`` (AR-010), never here.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from agent_runtime.contracts import RunContext
from agent_runtime.memory.candidate import MemoryCandidate
from agent_runtime.memory.query import MemoryQuery
from agent_runtime.memory.result import MemoryResult


@runtime_checkable
class MemoryProvider(Protocol):
    """Retrieves and commits memories. No built-in identity — like
    ``ModelProvider``, keyed externally by a ``MemoryProviderRegistry``."""

    async def retrieve(self, query: MemoryQuery, *, context: RunContext) -> Sequence[MemoryResult]: ...

    async def commit(self, candidate: MemoryCandidate, *, context: RunContext) -> MemoryResult: ...
