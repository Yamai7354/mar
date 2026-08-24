"""``ChildRunOutcome`` — what running a child yields (AR-014)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from agent_runtime.contracts import RunResult, RunStatus


class ChildRunOutcome(BaseModel):
    """A completed (or budget-rejected) child run, plus whether its failure — if any — was contained.

    ``contained`` only means something when ``result.status`` is not
    ``SUCCEEDED``: ``True`` means the configured containment policy decided
    this failure should *not* propagate to the parent (project rule from
    AR-014's own acceptance criteria — "child failures can be propagated or
    contained by policy"); ``False`` means it should. It is always ``False``
    for a successful child, and always ``False`` for a budget rejection —
    exceeding ``RunBudget.max_child_runs`` is a hard limit, not a
    containment decision, so it is never eligible to be contained.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    result: RunResult
    contained: bool = False

    @property
    def failed_and_not_contained(self) -> bool:
        """Whether this child's failure should propagate to the parent."""
        return self.result.status is not RunStatus.SUCCEEDED and not self.contained
