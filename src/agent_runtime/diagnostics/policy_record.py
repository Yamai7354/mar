"""``PolicyDecisionRecord`` — one PolicyEvaluated event, structured for a run trace (AR-015)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PolicyDecisionRecord(BaseModel):
    """A single policy decision as it appears in a run's trace.

    Mirrors ``PolicyDecision`` (AR-002) plus the ``stage`` the kernel tags
    its own pre-/post-run checkpoints with (``"pre_run"``/``"post_run"``) —
    reconstructed purely from a ``PolicyEvaluated`` ``RuntimeEvent``'s
    payload, never from a live ``PolicyDecision`` object.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    stage: str | None = None
    action: str
    allowed: bool
    policy_id: str
    reason: str
    occurred_at: datetime
