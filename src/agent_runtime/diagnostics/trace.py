"""``RunTrace`` — a single run's reconstructed diagnostic picture (AR-015)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import RuntimeEvent
from agent_runtime.diagnostics.policy_record import PolicyDecisionRecord
from agent_runtime.diagnostics.span import ComponentSpan


class RunTrace(BaseModel):
    """Everything reconstructable about one run from its own ``RuntimeEvent``s,
    with child runs (AR-014) nested underneath.

    Built entirely by ``agent_runtime.diagnostics.build_run_trace(s)`` from a
    flat list of events — never by any subsystem logging directly to this
    shape (project requirement: diagnostics derive from runtime events, not
    subsystem-specific logging).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    parent_run_id: str | None = None
    status: str = Field(
        description='"succeeded"/"failed"/"cancelled"/"timed_out"/"in_progress", inferred from '
        "this run's terminal RunStarted/RunCompleted/RunFailed/RunCancelled events."
    )
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_seconds: float | None = None
    timeline: list[RuntimeEvent] = Field(
        default_factory=list, description="This run's own events, in timestamp order."
    )
    spans: list[ComponentSpan] = Field(default_factory=list)
    policy_decisions: list[PolicyDecisionRecord] = Field(default_factory=list)
    children: list["RunTrace"] = Field(
        default_factory=list, description="Child runs (AR-014), nested by parent_run_id."
    )
