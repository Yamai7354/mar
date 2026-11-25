"""RunResult — the terminal output contract for a run."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent_runtime.contracts.errors import RunError
from agent_runtime.contracts.events import RuntimeEvent
from agent_runtime.contracts.metadata import RunMetadata
from agent_runtime.contracts.status import RunStatus
from agent_runtime.contracts.usage import UsageRecord


class RunResult(BaseModel):
    """The outcome of a run, returned by ``runtime.run(request)``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    agent_id: str | None = None
    parent_run_id: str | None = None
    status: RunStatus
    output: Any = Field(default=None, description="Domain-defined output payload. Opaque to the runtime.")
    errors: list[RunError] = Field(default_factory=list)
    usage: UsageRecord = Field(default_factory=UsageRecord)
    diagnostics: dict[str, Any] = Field(
        default_factory=dict,
        description="Lightweight inline diagnostics. AR-015 builds richer, event-derived diagnostics on top of this.",
    )
    events: list[RuntimeEvent] = Field(
        default_factory=list, description="Events emitted during this run, in emission order."
    )
    metadata: RunMetadata = Field(default_factory=RunMetadata)
    committed: bool = Field(
        default=False,
        description=(
            "True when the executor entered its commit phase (RunControl.begin_commit) -- "
            "the run's durable effects may exist regardless of status."
        ),
    )
    warnings: list[RunError] = Field(
        default_factory=list,
        description=(
            "Non-fatal conditions, e.g. a cancellation, deadline, budget, or post-run policy "
            "decision that arrived after the run had committed."
        ),
    )

    @model_validator(mode="after")
    def _failed_or_cancelled_needs_reason(self) -> "RunResult":
        if self.status in (RunStatus.FAILED, RunStatus.TIMED_OUT) and not self.errors:
            raise ValueError(f"RunResult with status={self.status.value} must include at least one RunError.")
        return self

    @classmethod
    def succeeded(
        cls,
        *,
        run_id: str,
        output: Any = None,
        agent_id: str | None = None,
        parent_run_id: str | None = None,
        usage: UsageRecord | None = None,
        events: list[RuntimeEvent] | None = None,
        diagnostics: dict[str, Any] | None = None,
        metadata: RunMetadata | None = None,
        committed: bool = False,
        warnings: list[RunError] | None = None,
    ) -> "RunResult":
        """Build a successful ``RunResult``."""
        return cls(
            run_id=run_id,
            agent_id=agent_id,
            parent_run_id=parent_run_id,
            status=RunStatus.SUCCEEDED,
            output=output,
            usage=usage or UsageRecord(),
            events=events or [],
            diagnostics=diagnostics or {},
            metadata=(metadata or RunMetadata()).completed(),
            committed=committed,
            warnings=warnings or [],
        )

    @classmethod
    def failed(
        cls,
        *,
        run_id: str,
        errors: list[RunError],
        agent_id: str | None = None,
        parent_run_id: str | None = None,
        status: RunStatus = RunStatus.FAILED,
        usage: UsageRecord | None = None,
        events: list[RuntimeEvent] | None = None,
        diagnostics: dict[str, Any] | None = None,
        metadata: RunMetadata | None = None,
        committed: bool = False,
        warnings: list[RunError] | None = None,
    ) -> "RunResult":
        """Build a failed (or timed-out / cancelled) ``RunResult``.

        ``status`` may be overridden to ``CANCELLED`` or ``TIMED_OUT``; both
        still require at least one ``RunError`` describing why.
        """
        if not errors:
            raise ValueError("failed() requires at least one RunError.")
        return cls(
            run_id=run_id,
            agent_id=agent_id,
            parent_run_id=parent_run_id,
            status=status,
            errors=errors,
            usage=usage or UsageRecord(),
            events=events or [],
            diagnostics=diagnostics or {},
            metadata=(metadata or RunMetadata()).completed(),
            committed=committed,
            warnings=warnings or [],
        )
