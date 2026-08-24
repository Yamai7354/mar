"""``MemoryEvent`` — a typed record of one memory-subsystem occurrence (AR-009).

Not a stored memory, and not a replacement for ``RuntimeEvent`` (AR-001) —
it's the typed shape ``MemoryGateway`` (see ``gateway.py``) puts inside a
``RuntimeEvent.payload`` when it publishes ``MemoryRetrieved``/
``MemoryProposed``/``MemoryCommitted`` (AR-004's ``EventType``), the same
role a structured payload plays for ``ToolBus``'s events. Kept as three
distinct kinds — not one generic "memory activity happened" event — because
``retrieved``, ``proposed``, and ``committed`` are meaningfully different
moments (project rule 13: a proposal is not automatically a commit, and
neither is automatic from a run's other activity).
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.memory.candidate import MemoryCandidate
from agent_runtime.memory.query import MemoryQuery
from agent_runtime.memory.result import MemoryResult


class MemoryEventKind(str, Enum):
    RETRIEVED = "retrieved"
    PROPOSED = "proposed"
    COMMITTED = "committed"


class MemoryEvent(BaseModel):
    """What happened in the memory subsystem for a single retrieve/propose/commit call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: MemoryEventKind
    query: MemoryQuery | None = None
    candidate: MemoryCandidate | None = None
    results: tuple[MemoryResult, ...] = Field(default_factory=tuple)
    metadata: dict[str, Any] = Field(default_factory=dict)
