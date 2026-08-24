"""``ComponentSpan`` — a component's start/end timing, reconstructed from event pairs (AR-015)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ComponentSpan(BaseModel):
    """One component's timing within a run, derived from matching a "start"
    event to its "end" event (e.g. ``ContextRequested``/``ContextAssembled``,
    ``ToolRequested``/``ToolCompleted``).

    ``ended_at``/``duration_seconds`` are ``None`` when the given event
    history contains the start but never an observed end — surfaced rather
    than hidden, since a truncated or still-in-flight event history is a
    legitimate diagnostic fact (this run's ``tool_call`` never returned) and
    not just missing data to silently drop.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    component: str = Field(description='e.g. "run", "context_assembly", "tool_call", "model_call".')
    run_id: str
    start_event_id: str
    end_event_id: str | None = None
    started_at: datetime
    ended_at: datetime | None = None
    duration_seconds: float | None = None
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Merged payload of the start and end events (end wins on key overlap)."
    )
