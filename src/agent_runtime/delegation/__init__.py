"""AR-014: Parent and Child Run Execution.

Subagents and delegated work run through the *same* execution model as
ordinary top-level requests (project rule 7: runs are the fundamental
execution primitive shared by user requests, delegation, and subagents) —
this ticket does not add a second, incompatible execution architecture for
multi-agent behavior.

``ChildRunDelegator.run_child`` builds a child ``RunRequest`` via AR-001's
own ``RunRequest.child_request()`` and drives it through
``AgentRuntime.run()`` exactly as any request goes through the kernel,
adding only what a child run needs beyond that: ``RunBudget.max_child_runs``
enforcement (AR-013's ``check_budget``, now actually consumed) before
spawning, and a ``PolicyGate`` consultation (reusing AR-002's own protocol)
to decide whether a failed child's failure should propagate to the parent
or be contained. ``ChildRunOutcome`` carries the child's ``RunResult`` plus
that containment decision; ``as_execution_outcome`` covers the common case
of turning an uncontained failure into the parent ``AgentExecutor``'s own
``ExecutionOutcome``.

Parent/child lineage (``parent_run_id``) and per-event run identification
were already structurally present since AR-001/AR-002 — every
``RuntimeEvent`` a child run emits already carries its own ``run_id`` and
its ``parent_run_id`` pointing at the parent, and ``RunResult.parent_run_id``
already round-trips. This ticket's integration tests exercise that existing
plumbing end-to-end (including a grandchild, proving lineage nests) rather
than adding new code for it.
"""

from __future__ import annotations

from agent_runtime.delegation.background import BackgroundRecord, BackgroundRuns
from agent_runtime.delegation.delegator import CHILD_RUN_FAILURE_ACTION, ChildRunDelegator
from agent_runtime.delegation.outcome import ChildRunOutcome
from agent_runtime.delegation.propagation import as_execution_outcome

__all__ = [
    "BackgroundRecord",
    "BackgroundRuns",
    "CHILD_RUN_FAILURE_ACTION",
    "ChildRunDelegator",
    "ChildRunOutcome",
    "as_execution_outcome",
]
