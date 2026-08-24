"""RunError — a structured, typed error surfaced by a run."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts.ids import new_error_id


class RunError(BaseModel):
    """A single structured error produced during execution.

    Deliberately generic: it has no knowledge of *why* it occurred beyond
    ``category`` and ``retryable`` — retry policy (AR-013) decides what to
    do with that information, this contract only carries it.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    error_id: str = Field(
        default_factory=new_error_id, description="Stable identifier for this error instance."
    )
    category: str = Field(
        description=(
            "Coarse machine-readable classification, e.g. 'model_timeout', "
            "'tool_failure', 'policy_denied', 'validation_error', 'cancelled'. "
            "Not an enum: the runtime kernel and its components each own "
            "their own category vocabulary."
        )
    )
    message: str = Field(description="Human-readable summary of what went wrong.")
    source: str = Field(
        description="Component that raised the error, e.g. 'kernel', 'tool_bus', 'model_provider'."
    )
    retryable: bool = Field(
        default=False, description="Whether a retry policy may reasonably retry the causing action."
    )
    detail: str | None = Field(default=None, description="Extended diagnostic detail, e.g. a traceback.")
    metadata: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
