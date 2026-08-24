"""``check_budget`` — turns budget exhaustion into a structured ``RunError`` (AR-013).

A pure function, deliberately decoupled from *where* the counts come from:
it takes plain integers rather than a ``RuntimeState`` or ``UsageRecord``
directly, since those two models name their counters differently
(``tool_call_count`` vs. ``tool_calls``) and neither should have to shape
itself around this one. The kernel calls this post-execution against a
completed run's ``UsageRecord``; an ``AgentExecutor`` wanting to short-circuit
*before* making another call can call it mid-execution against its own
live ``RuntimeState`` (AR-011) — same function, same acceptance criterion
("budget exhaustion generates a structured result"), two different callers.

Checks in a fixed order and returns the *first* violation (deny-overrides,
matching ``PolicyEngine``'s evaluation order) rather than collecting every
exceeded limit — one clear reason is more actionable than a bundle.
"""

from __future__ import annotations

from agent_runtime.budget.run_budget import RunBudget
from agent_runtime.contracts import RunError

_CATEGORY = "budget_exceeded"


def check_budget(
    budget: RunBudget,
    *,
    model_calls: int = 0,
    tool_calls: int = 0,
    child_runs: int = 0,
    tokens: int = 0,
) -> RunError | None:
    """Return a structured ``RunError`` if any limit in ``budget`` is exceeded, else ``None``."""
    checks = (
        ("max_model_calls", budget.max_model_calls, model_calls),
        ("max_tool_calls", budget.max_tool_calls, tool_calls),
        ("max_child_runs", budget.max_child_runs, child_runs),
        ("max_tokens", budget.max_tokens, tokens),
    )
    for field_name, limit, actual in checks:
        if limit is not None and actual > limit:
            return RunError(
                category=_CATEGORY,
                message=f"{field_name} of {limit} exceeded (actual: {actual})",
                source="budget",
                retryable=False,
                metadata={"limit_field": field_name, "limit": limit, "actual": actual},
            )
    return None
