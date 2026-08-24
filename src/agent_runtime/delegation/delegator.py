"""``ChildRunDelegator`` — runs a subagent/delegated task as an ordinary run (AR-014).

The ticket's own requirement is the whole point: "do not create a separate
incompatible execution architecture solely for multi-agent behavior."
``run_child`` builds a child ``RunRequest`` via AR-001's own
``RunRequest.child_request()`` (``parent_run_id=<this run>``, already
built and unused until now) and drives it through the *exact same*
``AgentRuntime.run()`` any top-level request goes through — the same
pre/post policy evaluation, the same event emission, the same budget and
timeout handling (AR-013). A child run is not a different kind of thing
from a user request; it is another ``RunRequest`` with its lineage set
(project rule 7: runs are the fundamental execution primitive shared by
user requests, delegation, and subagents).

What this class *adds* on top of a bare ``runtime.run(child_request)``
call is exactly AR-014's other two acceptance criteria: enforcing
``RunBudget.max_child_runs`` before spawning (reusing AR-013's
``check_budget``), and consulting a ``PolicyGate`` to decide whether a
child's failure should propagate to the parent or be contained — reusing
the kernel's own ``PolicyGate`` protocol (AR-002) rather than inventing a
parallel containment mechanism, matching the "reuse the kernel's seams"
pattern AR-006 through AR-009 established.

Deliberately does *not* track child-run counts itself: like every other
``RuntimeState`` counter (AR-011), incrementing ``child_run_count`` after a
successful spawn is the calling ``AgentExecutor``'s responsibility (via
``get_runtime_state``/``with_runtime_state``), the same way it already
owns incrementing ``tool_call_count``/``model_call_count`` around its own
``ToolBus``/``ModelProvider`` calls. This keeps ``ChildRunDelegator``
itself stateless per call.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.budget import check_budget, get_run_budget
from agent_runtime.contracts import RunContext, RunResult, RunStatus
from agent_runtime.delegation.outcome import ChildRunOutcome
from agent_runtime.kernel import AgentRuntime, AllowAllPolicyGate, PolicyGate
from agent_runtime.state import get_runtime_state

CHILD_RUN_FAILURE_ACTION = "child_run_failure"
"""The PolicyGate action name consulted when a child run does not succeed.
``allowed=True`` means "contain this failure, don't propagate it to the
parent"; ``allowed=False`` means "propagate it"."""


class ChildRunDelegator:
    """Spawns child runs for a parent run, through the same kernel every run goes through."""

    def __init__(self, *, runtime: AgentRuntime, policy_gate: PolicyGate | None = None) -> None:
        self._runtime = runtime
        self._policy_gate = policy_gate or AllowAllPolicyGate()

    async def run_child(
        self,
        parent_context: RunContext,
        *,
        agent_id: str,
        input: Any = None,
        session_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        constraints: dict[str, Any] | None = None,
    ) -> ChildRunOutcome:
        """Run ``agent_id`` as a child of ``parent_context``'s run.

        Checks ``RunBudget.max_child_runs`` (read off ``parent_context``)
        against the *current* ``RuntimeState.child_run_count`` before
        spawning — a hard limit, rejected without ever calling
        ``AgentRuntime.run`` and never eligible for containment. Otherwise
        delegates to ``AgentRuntime.run`` exactly as a top-level request
        would, then — only if the child did not succeed — consults the
        configured ``PolicyGate`` for a containment decision.
        """
        parent_request = parent_context.request
        budget = get_run_budget(parent_context)
        state = get_runtime_state(parent_context)

        child_request = parent_request.child_request(
            agent_id=agent_id,
            input=input,
            session_id=session_id,
            metadata=metadata,
            constraints=constraints,
        )

        budget_error = check_budget(budget, child_runs=state.child_run_count + 1)
        if budget_error is not None:
            rejected = RunResult.failed(
                run_id=child_request.run_id,
                agent_id=child_request.agent_id,
                parent_run_id=child_request.parent_run_id,
                status=RunStatus.FAILED,
                errors=[budget_error],
            )
            return ChildRunOutcome(result=rejected, contained=False)

        child_result = await self._runtime.run(child_request)

        if child_result.status is RunStatus.SUCCEEDED:
            return ChildRunOutcome(result=child_result, contained=False)

        decision = await self._policy_gate.evaluate(
            action=CHILD_RUN_FAILURE_ACTION,
            context=parent_context,
            metadata={
                "child_run_id": child_result.run_id,
                "child_agent_id": child_result.agent_id,
                "child_status": child_result.status.value,
            },
        )
        return ChildRunOutcome(result=child_result, contained=decision.allowed)
