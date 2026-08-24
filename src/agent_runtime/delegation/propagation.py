"""``as_execution_outcome`` — the "propagate" half of AR-014's containment decision.

An ``AgentExecutor`` that spawned a child via ``ChildRunDelegator`` and got
back an uncontained failure (``ChildRunOutcome.failed_and_not_contained``)
still owns turning that into its *own* ``ExecutionOutcome`` — the delegator
only decides *whether* to propagate, not what the parent's own failure
should look like, since only the executor knows how much else it already
did this run (partial output, other usage already spent). This helper
covers the common case: reuse the child's own errors/usage/diagnostics
verbatim, tagged with which child produced them.
"""

from __future__ import annotations

from agent_runtime.contracts import RunError
from agent_runtime.delegation.outcome import ChildRunOutcome
from agent_runtime.kernel import ExecutionOutcome


def as_execution_outcome(outcome: ChildRunOutcome) -> ExecutionOutcome:
    """Build an ``ExecutionOutcome`` carrying a failed, uncontained child's own
    errors/status/usage/diagnostics forward as the parent's own failure.

    Only meaningful when ``outcome.failed_and_not_contained`` is ``True`` —
    call sites should check that first; this does not itself decide
    whether to propagate.
    """
    result = outcome.result
    errors = result.errors or [
        RunError(
            category="child_run_failed",
            message=f"Child run {result.run_id} ended with status={result.status.value} but reported no errors.",
            source="delegation",
        )
    ]
    return ExecutionOutcome.fail(
        errors,
        status=result.status,
        usage=result.usage,
        diagnostics={**result.diagnostics, "failed_child_run_id": result.run_id},
    )
