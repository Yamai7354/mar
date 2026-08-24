"""RunMetadata — provenance and bookkeeping carried alongside a run."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RunMetadata(BaseModel):
    """Provenance and bookkeeping for a run.

    Distinct from a run's *input* or *output*: this is data *about* the run
    (when it was created/started/completed, who/what initiated it, free-form
    tags) rather than domain content. Keeping this separate lets diagnostics
    (AR-015) and provenance tracking (project instructions, rule 14) work
    uniformly across every run regardless of agent or application.
    """

    model_config = ConfigDict(extra="forbid")

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    completed_at: datetime | None = None
    source: str = Field(
        default="unknown",
        description="What initiated the run, e.g. 'user', 'agent', 'scheduler', 'system'.",
    )
    tags: dict[str, str] = Field(default_factory=dict)
    extra: dict[str, Any] = Field(default_factory=dict)

    def started(self) -> "RunMetadata":
        """Return a copy with ``started_at`` set to now (no-op if already set)."""
        if self.started_at is not None:
            return self
        return self.model_copy(update={"started_at": datetime.now(timezone.utc)})

    def completed(self) -> "RunMetadata":
        """Return a copy with ``completed_at`` set to now (no-op if already set)."""
        if self.completed_at is not None:
            return self
        return self.model_copy(update={"completed_at": datetime.now(timezone.utc)})
