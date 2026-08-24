"""RuntimeEvent — the generic envelope for all runtime activity.

AR-001 defines only the envelope. The concrete event-type catalog
(``RunStarted``, ``ModelRequested``, ``ToolCompleted``, ...) and the bus that
delivers these to subscribers belong to AR-004 — kept separate here so this
contract doesn't presume that taxonomy and stays independent of any specific
subsystem.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts.ids import new_event_id


class RuntimeEvent(BaseModel):
    """A single, serializable unit of runtime activity.

    Every event carries enough metadata on its own to determine where it
    came from and which run (and lineage) it belongs to, per the runtime's
    provenance requirement, without any subscriber-specific knowledge baked
    in — subscribers (diagnostics, UI streaming, audit log, memory
    ingestion) interpret ``event_type``/``payload`` on their own terms.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str = Field(default_factory=new_event_id)
    run_id: str
    parent_run_id: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = Field(description="Component that emitted the event, e.g. 'kernel', 'tool_bus'.")
    event_type: str = Field(
        description="Event type name, e.g. 'RunStarted'. AR-004 defines the standard catalog."
    )
    payload: dict[str, Any] = Field(default_factory=dict)
