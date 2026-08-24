"""``MemoryCandidate`` — something proposed for storage, not yet committed (AR-009).

Kept as its own contract, distinct from ``MemoryResult`` (project rule 14:
preserve provenance; also mirrors project rule 13's "runtime events are not
automatically memories" — a candidate is an explicit proposal, never a
stored fact until something calls ``MemoryProvider.commit``/
``MemoryGateway.commit``). Has no ``memory_id`` of its own: that's assigned
only once actually committed.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MemoryCandidate(BaseModel):
    """A proposed memory: content plus the provenance of where it came from."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    content: Any = None
    source: str = Field(default="", description="What proposed this candidate, e.g. 'kernel', 'agent-1-executor'.")
    metadata: dict[str, Any] = Field(default_factory=dict)
