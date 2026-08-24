"""``MemoryResult`` — a single retrieved (or newly committed) memory (AR-009)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.memory.ids import new_memory_id


class MemoryResult(BaseModel):
    """One stored memory, as returned by ``MemoryProvider.retrieve`` or
    ``MemoryProvider.commit``.

    ``score`` is optional and provider-defined (relevance, recency,
    similarity, ...) — ``None`` when the provider doesn't rank results (e.g.
    the record just committed, or a provider that always returns everything).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    memory_id: str = Field(default_factory=new_memory_id)
    content: Any = None
    score: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
