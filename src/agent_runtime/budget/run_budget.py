"""``RunBudget`` — the concrete resource-limit shape AR-001 deferred (AR-013).

``RunRequest.constraints`` (AR-001) was deliberately left as a generic
``dict[str, Any]`` rather than a typed budget model, precisely so this
ticket could own the concrete shape without forcing a breaking change to
AR-001's contract. ``RunBudget.from_constraints`` is the bridge: it reads
the suggested budget fields out of that generic mapping, ignoring anything
it doesn't recognize (an unrecognized key is a different ticket's
constraint, not an error here).

Threaded through ``RunContext`` via the same dynamic-attribute pattern used
for ``cancellation_token`` (AR-002) and ``RuntimeState``/``granted_capabilities``
(AR-011/AR-007) — ``get_run_budget``/``with_run_budget`` mirror
``get_runtime_state``/``with_runtime_state`` exactly.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import RunContext

_RUN_BUDGET_ATTR = "run_budget"


class RunBudget(BaseModel):
    """Resource limits for a single run. Every field ``None`` means "unlimited".

    All fields are optional and independent — a caller sets only the limits
    it cares about. Enforcement is not this model's job (see
    ``agent_runtime.budget.check_budget``); this is pure data, matching
    every other "distinct from the thing that acts on it" split in this
    runtime (``Capability``/``CapabilitySet`` vs. ``Policy``, project rule 11).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    max_model_calls: int | None = Field(default=None, ge=0)
    max_tool_calls: int | None = Field(default=None, ge=0)
    max_child_runs: int | None = Field(default=None, ge=0)
    max_tokens: int | None = Field(default=None, ge=0)
    timeout_seconds: float | None = Field(default=None, gt=0)

    @classmethod
    def from_constraints(cls, constraints: dict[str, Any] | None) -> "RunBudget":
        """Build a ``RunBudget`` from ``RunRequest.constraints``.

        Only the fields this model declares are read; every other key in
        ``constraints`` is some other ticket's concern and is silently
        ignored here (this runtime's constraints mapping is shared, generic
        space — AR-013 doesn't own the whole thing, just these fields).
        """
        if not constraints:
            return cls()
        recognized = {name: constraints[name] for name in cls.model_fields if name in constraints}
        return cls.model_validate(recognized)


def get_run_budget(context: RunContext) -> RunBudget:
    """Read the ``RunBudget`` attached to ``context``, or an unlimited default if none is attached."""
    budget = getattr(context, _RUN_BUDGET_ATTR, None)
    if not isinstance(budget, RunBudget):
        return RunBudget()
    return budget


def with_run_budget(context: RunContext, budget: RunBudget) -> RunContext:
    """Return a copy of ``context`` with ``budget`` attached as its ``RunBudget``."""
    return context.model_copy(update={_RUN_BUDGET_ATTR: budget})
