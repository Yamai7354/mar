"""AgentRuntime — the runtime kernel (AR-002).

The kernel coordinates dependency-injected components to carry a single
``RunRequest`` through to a ``RunResult``::

    accept RunRequest -> create RunContext -> resolve agent
    -> evaluate pre-run policy -> delegate execution -> collect outcome
    -> evaluate post-run policy -> emit lifecycle events -> return RunResult

Per project rule 6, the kernel *coordinates* — it does not implement model
calls, database access, tool execution, memory access, or prompt
construction itself. Those live behind ``AgentExecutor`` (obtained via
``AgentResolver``) and, in later tickets, behind the model/tool/memory/
context abstractions a real executor is built from.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from agent_runtime.budget import RunBudget, check_budget, with_run_budget
from agent_runtime.contracts import (
    RunContext,
    RunError,
    RunRequest,
    RunResult,
    RunStatus,
    RuntimeEvent,
    UsageRecord,
)
from agent_runtime.events import EventType
from agent_runtime.kernel.defaults import AllowAllPolicyGate, NullEventPublisher
from agent_runtime.kernel.protocols import AgentNotFoundError, AgentResolver, EventPublisher, PolicyGate

_FAILURE_EVENT_TYPES: dict[RunStatus, str] = {
    RunStatus.FAILED: EventType.RUN_FAILED.value,
    RunStatus.TIMED_OUT: EventType.RUN_FAILED.value,
    RunStatus.CANCELLED: EventType.RUN_CANCELLED.value,
}


class AgentRuntime:
    """The runtime kernel. See module docstring for the coordination flow.

    Every dependency is injected through the constructor (project rule 15);
    ``policy_gate`` and ``event_publisher`` default to permissive/no-op
    implementations so the kernel is usable standalone, but ``agent_resolver``
    is required — a kernel with nothing to resolve agents through can't
    execute anything.
    """

    def __init__(
        self,
        *,
        agent_resolver: AgentResolver,
        policy_gate: PolicyGate | None = None,
        event_publisher: EventPublisher | None = None,
    ) -> None:
        self._agent_resolver = agent_resolver
        self._policy_gate: PolicyGate = policy_gate or AllowAllPolicyGate()
        self._event_publisher: EventPublisher = event_publisher or NullEventPublisher()
        self._cancellation_tokens: dict[str, asyncio.Event] = {}

    async def run(self, request: RunRequest) -> RunResult:
        """Execute ``request`` to completion and return its ``RunResult``."""
        result: RunResult | None = None
        async for _event, maybe_result in self._execute(request):
            if maybe_result is not None:
                result = maybe_result
        assert result is not None  # _execute always yields exactly one (event, result) pair before returning
        return result

    def stream(self, request: RunRequest) -> AsyncIterator[RuntimeEvent]:
        """Execute ``request``, yielding each ``RuntimeEvent`` as it is emitted.

        Shares the same execution path as ``run`` (``_execute``) rather than
        being a second, parallel implementation — user requests, delegated
        runs, and streamed runs all go through one execution model (project
        rule 7).
        """

        async def _events_only() -> AsyncIterator[RuntimeEvent]:
            async for event, _result in self._execute(request):
                yield event

        return _events_only()

    def cancel(self, run_id: str) -> bool:
        """Request cancellation of an in-flight run.

        Cooperative: sets a token an ``AgentExecutor`` may observe on the
        ``RunContext`` it was given (``context.cancellation_token``), and
        that the kernel itself checks before delegating execution. This
        method itself is unchanged since AR-002; real propagation to child
        runs is AR-013's ``agent_runtime.budget.CancellationController``,
        layered on top of this same token by wrapping it with
        ``CancellationController(token=...)`` and deriving children via
        ``.child()`` (AR-014's job to actually spawn from). Returns whether
        ``run_id`` was active in this kernel instance.
        """
        token = self._cancellation_tokens.get(run_id)
        if token is None:
            return False
        token.set()
        return True

    async def _execute(
        self, request: RunRequest
    ) -> AsyncIterator[tuple[RuntimeEvent, RunResult | None]]:
        """The single execution path shared by ``run`` and ``stream``.

        Yields ``(event, None)`` for every intermediate event, and exactly
        one final ``(event, result)`` pair carrying the terminal RunResult.
        """
        context = RunContext.from_request(request)
        budget = RunBudget.from_constraints(request.constraints)
        context = with_run_budget(context, budget)
        cancellation_token = asyncio.Event()
        self._cancellation_tokens[request.run_id] = cancellation_token
        emitted: list[RuntimeEvent] = []

        def emit(event_type: str, payload: dict[str, Any] | None = None, *, source: str = "kernel") -> RuntimeEvent:
            event = RuntimeEvent(
                run_id=context.run_id,
                parent_run_id=context.parent_run_id,
                source=source,
                event_type=event_type,
                payload=payload or {},
            )
            emitted.append(event)
            self._event_publisher.publish(event)
            return event

        def build_failed(
            status: RunStatus,
            errors: list[RunError],
            *,
            usage: UsageRecord | None = None,
            diagnostics: dict[str, Any] | None = None,
        ) -> RunResult:
            # NB: call only *after* the terminal emit() so `emitted` includes it.
            return RunResult.failed(
                run_id=request.run_id,
                agent_id=request.agent_id,
                parent_run_id=request.parent_run_id,
                status=status,
                errors=errors,
                usage=usage or UsageRecord(),
                diagnostics=diagnostics or {},
                events=list(emitted),
                metadata=context.metadata,
            )

        try:
            yield emit(
                EventType.RUN_STARTED.value, {"agent_id": request.agent_id, "session_id": request.session_id}
            ), None
            context = context.model_copy(
                update={"status": RunStatus.RUNNING, "metadata": context.metadata.started()}
            )

            # 1. pre-run policy
            pre_decision = await self._policy_gate.evaluate(action="run", context=context)
            yield emit(
                EventType.POLICY_EVALUATED.value,
                {"stage": "pre_run", **pre_decision.model_dump(mode="json")},
                source="policy_gate",
            ), None
            if not pre_decision.allowed:
                error = RunError(
                    category="policy_denied",
                    message=pre_decision.reason,
                    source="policy_gate",
                    metadata={"policy_id": pre_decision.policy_id, "stage": "pre_run"},
                )
                final_event = emit(EventType.RUN_FAILED.value, {"reason": "policy_denied"})
                yield final_event, build_failed(RunStatus.FAILED, [error])
                return

            if cancellation_token.is_set():
                error = RunError(
                    category="cancelled",
                    message="Run was cancelled before execution started.",
                    source="kernel",
                )
                final_event = emit(EventType.RUN_CANCELLED.value, {"reason": "cancelled_before_start"})
                yield final_event, build_failed(RunStatus.CANCELLED, [error])
                return

            # 2. resolve agent
            try:
                resolved = await self._agent_resolver.resolve(request.agent_id)
            except AgentNotFoundError as exc:
                error = RunError(category="agent_not_found", message=str(exc), source="agent_resolver")
                final_event = emit(EventType.RUN_FAILED.value, {"reason": "agent_not_found"})
                yield final_event, build_failed(RunStatus.FAILED, [error])
                return

            # 3. assemble what execution needs (minimal at this ticket: the cancellation
            #    token; full context assembly is AR-008's pipeline) and delegate.
            exec_context = context.model_copy(update={"cancellation_token": cancellation_token})
            try:
                if budget.timeout_seconds is not None:
                    outcome = await asyncio.wait_for(
                        resolved.executor.execute(exec_context), timeout=budget.timeout_seconds
                    )
                else:
                    outcome = await resolved.executor.execute(exec_context)
            except asyncio.TimeoutError:
                error = RunError(
                    category="timeout",
                    message=f"Run exceeded its configured timeout of {budget.timeout_seconds}s.",
                    source="kernel",
                    metadata={"timeout_seconds": budget.timeout_seconds},
                )
                final_event = emit(EventType.RUN_FAILED.value, {"reason": "timeout"})
                yield final_event, build_failed(RunStatus.TIMED_OUT, [error])
                return
            except Exception as exc:  # noqa: BLE001 - an executor's internal failure becomes a RunError, not a crash
                error = RunError(
                    category="execution_error",
                    message=str(exc) or exc.__class__.__name__,
                    source="agent_executor",
                    detail=repr(exc),
                )
                final_event = emit(EventType.RUN_FAILED.value, {"reason": "execution_error"})
                yield final_event, build_failed(RunStatus.FAILED, [error])
                return

            # 3b. budget check: a *successful* outcome that nonetheless exceeded its
            # configured resource limits is reported as a structured budget_exceeded
            # failure rather than let through as a success (AR-013 acceptance
            # criterion: "budget exhaustion generates a structured result"). A
            # non-successful outcome already carries its own errors and is left as-is.
            if outcome.status is RunStatus.SUCCEEDED:
                budget_error = check_budget(
                    budget,
                    model_calls=outcome.usage.model_calls,
                    tool_calls=outcome.usage.tool_calls,
                    child_runs=outcome.usage.child_runs,
                    tokens=outcome.usage.total_tokens,
                )
                if budget_error is not None:
                    final_event = emit(EventType.RUN_FAILED.value, {"reason": "budget_exceeded"})
                    yield final_event, build_failed(
                        RunStatus.FAILED, [budget_error], usage=outcome.usage, diagnostics=outcome.diagnostics
                    )
                    return

            for inner_event in outcome.events:
                emitted.append(inner_event)
                self._event_publisher.publish(inner_event)
                yield inner_event, None

            # 4. post-run policy
            post_decision = await self._policy_gate.evaluate(
                action="complete", context=exec_context, metadata={"status": outcome.status.value}
            )
            yield emit(
                EventType.POLICY_EVALUATED.value,
                {"stage": "post_run", **post_decision.model_dump(mode="json")},
                source="policy_gate",
            ), None
            if not post_decision.allowed:
                error = RunError(
                    category="policy_denied",
                    message=post_decision.reason,
                    source="policy_gate",
                    metadata={"policy_id": post_decision.policy_id, "stage": "post_run"},
                )
                final_event = emit(EventType.RUN_FAILED.value, {"reason": "policy_denied_post_run"})
                yield final_event, build_failed(
                    RunStatus.FAILED, [*outcome.errors, error], usage=outcome.usage, diagnostics=outcome.diagnostics
                )
                return

            # 5. collect result
            if outcome.status is RunStatus.SUCCEEDED:
                final_event = emit(EventType.RUN_COMPLETED.value, {"status": "succeeded"})
                yield final_event, RunResult.succeeded(
                    run_id=request.run_id,
                    agent_id=request.agent_id,
                    parent_run_id=request.parent_run_id,
                    output=outcome.output,
                    usage=outcome.usage,
                    diagnostics=outcome.diagnostics,
                    events=list(emitted),
                    metadata=context.metadata,
                )
                return

            event_type = _FAILURE_EVENT_TYPES.get(outcome.status, EventType.RUN_FAILED.value)
            errors = outcome.errors or [
                RunError(
                    category="unknown",
                    message=f"Execution ended with status={outcome.status.value} but reported no errors.",
                    source="agent_executor",
                )
            ]
            final_event = emit(event_type, {"status": outcome.status.value})
            yield final_event, build_failed(
                outcome.status, errors, usage=outcome.usage, diagnostics=outcome.diagnostics
            )
        finally:
            self._cancellation_tokens.pop(request.run_id, None)
