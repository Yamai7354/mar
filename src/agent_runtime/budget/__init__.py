"""AR-013: Budgets, Retry, Cancellation, and Timeouts.

Makes failure and resource control first-class runtime features:

* ``RunBudget`` — the concrete shape AR-001's ``RunRequest.constraints`` left
  generic (max model/tool calls, max child runs, max tokens, a timeout),
  threaded through ``RunContext`` via ``get_run_budget``/``with_run_budget``
  (the same dynamic-attribute pattern as ``cancellation_token``/``RuntimeState``).
* ``check_budget`` — turns an exceeded limit into a structured ``RunError``
  (category ``"budget_exceeded"``), callable both by the kernel
  (post-execution, against a run's final ``UsageRecord``) and by an
  ``AgentExecutor`` (mid-execution, against its own live ``RuntimeState``).
* ``RetryPolicy`` — deterministic retry decisions (``should_retry``,
  ``next_delay_seconds``) honoring ``RunError.retryable`` plus an explicit
  never-retry category list (policy denial, cancellation, validation
  failure) that wins regardless of the ``retryable`` flag.
* ``CancellationController`` — layers real parent/child propagation on top
  of AR-002's existing ``asyncio.Event``-based ``cancellation_token``,
  ahead of AR-014 wiring it into actual child-run spawning.

The kernel (``AgentRuntime``) uses ``RunBudget``/``check_budget`` directly
for timeout enforcement and post-execution budget checks — the one place in
this ticket where extending the kernel itself, rather than composing
alongside it, is the point (project rule 6: the kernel owns execution
mechanics, and budgets/timeouts/cancellation *are* execution mechanics).
``RetryPolicy`` and ``CancellationController``, by contrast, are consumed by
whatever calls the kernel or drives an ``AgentExecutor`` — the kernel
itself does not loop or fan out cancellation on their behalf.
"""

from __future__ import annotations

from agent_runtime.budget.cancellation import CancellationController
from agent_runtime.budget.checker import check_budget
from agent_runtime.budget.retry import DEFAULT_NON_RETRYABLE_CATEGORIES, RetryPolicy
from agent_runtime.budget.run_budget import RunBudget, get_run_budget, with_run_budget

__all__ = [
    "CancellationController",
    "DEFAULT_NON_RETRYABLE_CATEGORIES",
    "RetryPolicy",
    "RunBudget",
    "check_budget",
    "get_run_budget",
    "with_run_budget",
]
