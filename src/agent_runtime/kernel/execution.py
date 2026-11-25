"""ExecutionOutcome — what an AgentExecutor returns to the kernel.

Mirrors ``RunResult`` in shape but deliberately excludes identity/lineage
fields (``run_id``, ``agent_id``, ``parent_run_id``) and provenance
(``RunMetadata``) — those belong to the kernel, which owns a run's identity
and lifecycle. An executor only reports *what happened* while it ran; the
kernel is responsible for turning that into a full ``RunResult``.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import RunError, RunStatus, RuntimeEvent, UsageRecord


class ExecutionOutcome(BaseModel):
    """The result of delegating execution to a resolved agent's executor."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: RunStatus = RunStatus.SUCCEEDED
    output: Any = Field(default=None, description="Domain-defined output payload. Opaque to the kernel.")
    errors: list[RunError] = Field(default_factory=list)
    usage: UsageRecord = Field(default_factory=UsageRecord)
    diagnostics: dict[str, Any] = Field(default_factory=dict)
    events: list[RuntimeEvent] = Field(
        default_factory=list,
        description="Events the executor emitted internally (e.g. ModelRequested, ToolCompleted in later tickets).",
    )
    committed: bool = Field(
        default=False,
        description="The executor's durable effects were committed (also inferred from RunControl).",
    )
    warnings: list[RunError] = Field(default_factory=list, description="Non-fatal conditions to report.")

    @classmethod
    def ok(
        cls,
        output: Any = None,
        *,
        usage: UsageRecord | None = None,
        diagnostics: dict[str, Any] | None = None,
        events: list[RuntimeEvent] | None = None,
        committed: bool = False,
        warnings: list[RunError] | None = None,
    ) -> "ExecutionOutcome":
        """Build a successful outcome."""
        return cls(
            status=RunStatus.SUCCEEDED,
            output=output,
            usage=usage or UsageRecord(),
            diagnostics=diagnostics or {},
            events=events or [],
            committed=committed,
            warnings=warnings or [],
        )

    @classmethod
    def fail(
        cls,
        errors: list[RunError],
        *,
        status: RunStatus = RunStatus.FAILED,
        usage: UsageRecord | None = None,
        diagnostics: dict[str, Any] | None = None,
        events: list[RuntimeEvent] | None = None,
    ) -> "ExecutionOutcome":
        """Build a non-successful outcome (FAILED / TIMED_OUT / CANCELLED)."""
        if not errors:
            raise ValueError("fail() requires at least one RunError.")
        return cls(
            status=status,
            errors=errors,
            usage=usage or UsageRecord(),
            diagnostics=diagnostics or {},
            events=events or [],
        )
