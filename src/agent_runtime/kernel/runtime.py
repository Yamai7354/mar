"""AgentRuntime — the runtime kernel (AR-002, extended with run control).

The kernel coordinates dependency-injected components to carry a single
``RunRequest`` through to a ``RunResult``::

    accept RunRequest -> create RunContext + RunControl -> (wait for the
    session's turn, if serialized) -> evaluate pre-run policy -> resolve
    agent -> execute (live events, deadline, cancellation) -> collect outcome
    -> budget check -> evaluate post-run policy -> emit lifecycle events
    -> return RunResult

Per project rule 6, the kernel *coordinates* -- it does not implement model
calls, database access, tool execution, memory access, or prompt
construction itself.

Execution mechanics the kernel owns (see ``kernel/control.py``):

* Every run is driven by its own task (``start`` returns a ``RunHandle``);
  ``run`` and ``stream`` are two ways of consuming that one execution path.
* Events an executor emits through ``RunControl.emit`` are published and
  streamed while the executor is still running.
* With ``serialize_sessions=True``, runs sharing a ``session_id`` execute one
  at a time in arrival order. A session is released only after the previous
  run's blocking workers have actually finished, so a cancelled run can never
  overlap the next one.
* Commit awareness: once the executor has entered its commit phase
  (``RunControl.begin_commit``), a deadline, cancellation, budget overrun, or
  post-run policy denial is reported as a warning on a result that keeps the
  executor's own status -- never as a failure of a run whose effects are
  already durable.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextlib
import contextvars
from collections.abc import AsyncIterator, Callable
from typing import Any, TypeVar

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
from agent_runtime.kernel.control import (
    BudgetExceededError,
    RunCancelledError,
    RunControl,
    bind_run_control,
    with_run_control,
)
from agent_runtime.kernel.defaults import AllowAllPolicyGate, NullEventPublisher
from agent_runtime.kernel.execution import ExecutionOutcome
from agent_runtime.kernel.protocols import AgentNotFoundError, AgentResolver, EventPublisher, PolicyGate

T = TypeVar("T")

_FAILURE_EVENT_TYPES: dict[RunStatus, str] = {
    RunStatus.FAILED: EventType.RUN_FAILED.value,
    RunStatus.TIMED_OUT: EventType.RUN_FAILED.value,
    RunStatus.CANCELLED: EventType.RUN_CANCELLED.value,
}

_END = object()


class RunHandle:
    """A started run: its live events, its eventual result, and cancellation."""

    def __init__(self, runtime: "AgentRuntime", request: RunRequest, control: RunControl) -> None:
        self._runtime = runtime
        self.request = request
        self.control = control
        self._result: asyncio.Future[RunResult] = control.loop.create_future()
        self._events: asyncio.Queue[Any] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None

    @property
    def run_id(self) -> str:
        return self.request.run_id

    @property
    def session_id(self) -> str | None:
        return self.request.session_id

    def done(self) -> bool:
        return self._result.done()

    @property
    def committed(self) -> bool:
        return self.control.commit_started

    def cancel(self, reason: str = "cancelled") -> bool:
        return self._runtime.cancel(self.run_id, reason=reason)

    async def result(self) -> RunResult:
        """Wait for the terminal ``RunResult``. Cancelling the waiter does not cancel the run."""
        return await asyncio.shield(self._result)

    async def events(self) -> AsyncIterator[RuntimeEvent]:
        """Every event of this run, in order, ending after the terminal event. Single consumer."""
        while True:
            item = await self._events.get()
            if item is _END:
                return
            yield item

    async def wait_settled(self) -> None:
        """Wait for the result *and* for every blocking worker of the run to finish."""
        with contextlib.suppress(Exception):
            await self.result()
        if self.control.workers_idle():
            return
        idle = asyncio.Event()
        self.control.when_workers_idle(idle.set)
        await idle.wait()


class AgentRuntime:
    """The runtime kernel. See module docstring for the coordination flow.

    Every dependency is injected through the constructor (project rule 15).
    ``policy_gate`` and ``event_publisher`` default to permissive/no-op
    implementations; ``agent_resolver`` is required. ``blocking_executor`` is
    where ``RunControl.to_thread`` runs blocking work (a shared default pool
    when omitted); applications that need single-threaded access to their
    own stores pass a one-worker executor.
    """

    def __init__(
        self,
        *,
        agent_resolver: AgentResolver,
        policy_gate: PolicyGate | None = None,
        event_publisher: EventPublisher | None = None,
        serialize_sessions: bool = False,
        blocking_executor: concurrent.futures.Executor | None = None,
    ) -> None:
        self._agent_resolver = agent_resolver
        self._policy_gate: PolicyGate = policy_gate or AllowAllPolicyGate()
        self._event_publisher: EventPublisher = event_publisher or NullEventPublisher()
        self._serialize_sessions = serialize_sessions
        self._blocking_executor = blocking_executor
        self._cancellation_tokens: dict[str, asyncio.Event] = {}
        self._handles: dict[str, RunHandle] = {}
        self._session_locks: dict[str, tuple[asyncio.Lock, int]] = {}

    # -- public API ------------------------------------------------------

    def start(self, request: RunRequest) -> RunHandle:
        """Start executing ``request`` in its own task and return its handle immediately."""
        loop = asyncio.get_running_loop()
        token = asyncio.Event()
        holder: dict[str, RunHandle] = {}

        def sink(event: RuntimeEvent) -> None:
            handle = holder.get("handle")
            if handle is not None:
                handle._live.put_nowait(event)  # noqa: SLF001 - RunHandle and kernel are a matched pair

        control = RunControl(
            run_id=request.run_id,
            parent_run_id=request.parent_run_id,
            budget=RunBudget.from_constraints(request.constraints),
            loop=loop,
            token=token,
            sink=sink,
            blocking_executor=self._blocking_executor,
        )
        handle = RunHandle(self, request, control)
        handle._live = asyncio.Queue()  # type: ignore[attr-defined]
        holder["handle"] = handle
        self._cancellation_tokens[request.run_id] = token
        self._handles[request.run_id] = handle
        handle._task = loop.create_task(self._drive(handle, token))
        return handle

    async def run(self, request: RunRequest) -> RunResult:
        """Execute ``request`` to completion and return its ``RunResult``.

        If the caller is cancelled while waiting, cancellation of the run is
        requested (the kernel then decides based on the run's commit state)
        and the caller's cancellation propagates.
        """
        handle = self.start(request)
        try:
            return await handle.result()
        except asyncio.CancelledError:
            self.cancel(request.run_id, reason="caller_cancelled")
            raise

    def stream(self, request: RunRequest) -> AsyncIterator[RuntimeEvent]:
        """Execute ``request``, yielding each ``RuntimeEvent`` as it is emitted.

        Same execution path as ``run``. Abandoning the stream before the run
        finishes requests cancellation of the run.
        """

        async def _events_only() -> AsyncIterator[RuntimeEvent]:
            handle = self.start(request)
            try:
                async for event in handle.events():
                    yield event
            finally:
                if not handle.done():
                    self.cancel(request.run_id, reason="stream_closed")

        return _events_only()

    def cancel(self, run_id: str, *, reason: str = "cancelled") -> bool:
        """Request cancellation of an in-flight run. Returns whether ``run_id`` was active.

        Cooperative: the executor observes ``context.cancellation_token`` /
        ``RunControl``. Before the run commits, cancellation ends it as
        CANCELLED; after it commits, the run finishes and reports a warning.
        """
        handle = self._handles.get(run_id)
        if handle is None:
            return False
        handle.control.request_cancel(reason)
        return True

    def active_runs(self, *, session_id: str | None = None) -> list[RunHandle]:
        handles = [h for h in self._handles.values() if not h.done()]
        if session_id is not None:
            handles = [h for h in handles if h.session_id == session_id]
        return handles

    async def run_blocking(self, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
        """Run ``fn`` on the runtime's blocking executor outside any run (context copied)."""
        from agent_runtime.kernel.control import _default_blocking_executor

        executor = self._blocking_executor or _default_blocking_executor()
        ctx = contextvars.copy_context()
        return await asyncio.wrap_future(executor.submit(ctx.run, fn, *args, **kwargs))

    async def aclose(self, *, reason: str = "shutdown", timeout: float | None = None) -> bool:
        """Cancel every active run and wait (up to ``timeout``) until they have settled."""
        handles = self.active_runs()
        for handle in handles:
            self.cancel(handle.run_id, reason=reason)
        if not handles:
            return True
        waiters = [asyncio.ensure_future(h.wait_settled()) for h in handles]
        _done, pending = await asyncio.wait(waiters, timeout=timeout)
        for waiter in pending:
            waiter.cancel()
        return not pending

    # -- internals ---------------------------------------------------------

    def _session_lock(self, session_id: str) -> asyncio.Lock:
        lock, users = self._session_locks.get(session_id, (None, 0))
        if lock is None:
            lock = asyncio.Lock()
        self._session_locks[session_id] = (lock, users + 1)
        return lock

    def _release_session(self, session_id: str, lock: asyncio.Lock) -> None:
        if lock.locked():
            lock.release()
        current, users = self._session_locks.get(session_id, (lock, 1))
        if users <= 1:
            self._session_locks.pop(session_id, None)
        else:
            self._session_locks[session_id] = (current, users - 1)

    async def _drive(self, handle: RunHandle, token: asyncio.Event) -> None:
        result: RunResult | None = None
        try:
            async for event, maybe_result in self._execute(handle, token):
                handle._events.put_nowait(event)  # noqa: SLF001
                if maybe_result is not None:
                    result = maybe_result
        except BaseException as exc:  # noqa: BLE001 - surfaced through the handle
            if not handle._result.done():  # noqa: SLF001
                if isinstance(exc, asyncio.CancelledError):
                    handle._result.cancel()  # noqa: SLF001
                else:
                    handle._result.set_exception(exc)  # noqa: SLF001
            handle._events.put_nowait(_END)  # noqa: SLF001
            self._handles.pop(handle.run_id, None)
            if isinstance(exc, asyncio.CancelledError):
                raise
            return
        assert result is not None  # _execute always ends with exactly one (event, result) pair
        self._handles.pop(handle.run_id, None)
        handle._result.set_result(result)  # noqa: SLF001
        handle._events.put_nowait(_END)  # noqa: SLF001

    async def _execute(
        self, handle: RunHandle, cancellation_token: asyncio.Event
    ) -> AsyncIterator[tuple[RuntimeEvent, RunResult | None]]:
        """The single execution path shared by ``run``, ``stream`` and ``start``.

        Yields ``(event, None)`` for every intermediate event, and exactly
        one final ``(event, result)`` pair carrying the terminal RunResult.
        """
        request = handle.request
        control = handle.control
        live: asyncio.Queue[RuntimeEvent] = handle._live  # type: ignore[attr-defined]
        loop = control.loop
        context = RunContext.from_request(request)
        budget = control.budget
        context = with_run_budget(context, budget)
        emitted: list[RuntimeEvent] = []
        kernel_warnings: list[RunError] = []
        session_release: Callable[[], None] | None = None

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

        def publish_live(event: RuntimeEvent) -> RuntimeEvent:
            emitted.append(event)
            self._event_publisher.publish(event)
            return event

        def drain_live() -> list[RuntimeEvent]:
            drained: list[RuntimeEvent] = []
            while True:
                try:
                    drained.append(publish_live(live.get_nowait()))
                except asyncio.QueueEmpty:
                    return drained

        def all_warnings(extra: list[RunError] | None = None) -> list[RunError]:
            return [*control.warnings, *kernel_warnings, *(extra or [])]

        def build_failed(
            status: RunStatus,
            errors: list[RunError],
            *,
            usage: UsageRecord | None = None,
            diagnostics: dict[str, Any] | None = None,
            warnings: list[RunError] | None = None,
        ) -> RunResult:
            # NB: call only *after* the terminal emit() so `emitted` includes it.
            return RunResult.failed(
                run_id=request.run_id,
                agent_id=request.agent_id,
                parent_run_id=request.parent_run_id,
                status=status,
                errors=errors,
                usage=usage or control.usage,
                diagnostics=diagnostics or {},
                events=list(emitted),
                metadata=context.metadata,
                committed=control.commit_started,
                warnings=all_warnings(warnings),
            )

        def warn(error: RunError) -> RuntimeEvent:
            kernel_warnings.append(error)
            return emit(EventType.RUN_WARNING.value, {"category": error.category, "message": error.message})

        try:
            yield emit(
                EventType.RUN_STARTED.value, {"agent_id": request.agent_id, "session_id": request.session_id}
            ), None

            # 0. per-session serialization
            if self._serialize_sessions and request.session_id:
                lock = self._session_lock(request.session_id)
                if lock.locked():
                    yield emit(EventType.RUN_QUEUED.value, {"session_id": request.session_id}), None
                try:
                    await lock.acquire()
                except BaseException:
                    self._release_session(request.session_id, lock)
                    raise
                sid = request.session_id
                session_release = lambda: self._release_session(sid, lock)  # noqa: E731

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

            if cancellation_token.is_set() or control.cancel_requested:
                error = RunError(
                    category="cancelled",
                    message="Run was cancelled before execution started.",
                    source="kernel",
                    metadata={"reason": control.cancel_reason},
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

            # 3. execute in its own task, streaming live events, enforcing the deadline.
            exec_context = context.model_copy(update={"cancellation_token": cancellation_token})
            exec_context = with_run_control(exec_context, control)
            task = loop.create_task(resolved.executor.execute(exec_context), context=bind_run_control(control))
            deadline = (loop.time() + budget.timeout_seconds) if budget.timeout_seconds is not None else None
            deadline_passed = False
            try:
                while True:
                    getter = loop.create_task(live.get())
                    wait_for = None if deadline is None or deadline_passed else max(0.0, deadline - loop.time())
                    done, _ = await asyncio.wait({task, getter}, timeout=wait_for, return_when=asyncio.FIRST_COMPLETED)
                    if not getter.done():
                        getter.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await getter
                    if getter.done() and not getter.cancelled():
                        yield publish_live(getter.result()), None
                    if task.done():
                        break
                    if not done:
                        # Deadline passed.
                        deadline_passed = True
                        control.request_cancel("timeout")
                        if control.commit_started:
                            yield warn(
                                RunError(
                                    category="timeout_after_commit",
                                    message=(
                                        f"Run exceeded its timeout of {budget.timeout_seconds}s after it committed; "
                                        "waiting for the commit phase to finish."
                                    ),
                                    source="kernel",
                                    metadata={"timeout_seconds": budget.timeout_seconds},
                                )
                            ), None
                            continue
                        task.cancel()
                        await asyncio.wait({task})
                        if not control.commit_started:
                            for event in drain_live():
                                yield event, None
                            error = RunError(
                                category="timeout",
                                message=f"Run exceeded its configured timeout of {budget.timeout_seconds}s.",
                                source="kernel",
                                metadata={"timeout_seconds": budget.timeout_seconds},
                            )
                            final_event = emit(EventType.RUN_FAILED.value, {"reason": "timeout"})
                            yield final_event, build_failed(RunStatus.TIMED_OUT, [error])
                            return
                        break
            except asyncio.CancelledError:
                # The driver itself is being cancelled (loop shutdown, aclose): stop the executor too.
                control.request_cancel("runtime_cancelled")
                if not task.done():
                    task.cancel()
                raise
            for event in drain_live():
                yield event, None

            # 3a. translate how execution ended.
            failure: tuple[RunStatus, RunError, str] | None = None
            outcome: ExecutionOutcome | None = None
            try:
                outcome = task.result()
            except (asyncio.CancelledError, RunCancelledError) as exc:
                reason = getattr(exc, "reason", None) or control.cancel_reason or "cancelled"
                if reason == "timeout":
                    failure = (
                        RunStatus.TIMED_OUT,
                        RunError(
                            category="timeout",
                            message=f"Run exceeded its configured timeout of {budget.timeout_seconds}s.",
                            source="kernel",
                            metadata={"timeout_seconds": budget.timeout_seconds},
                        ),
                        "timeout",
                    )
                else:
                    failure = (
                        RunStatus.CANCELLED,
                        RunError(category="cancelled", message=f"Run was cancelled ({reason}).", source="kernel",
                                 metadata={"reason": reason}),
                        "cancelled",
                    )
            except BudgetExceededError as exc:
                failure = (RunStatus.FAILED, exc.error, "budget_exceeded")
            except Exception as exc:  # noqa: BLE001 - an executor's internal failure becomes a RunError, not a crash
                failure = (
                    RunStatus.FAILED,
                    RunError(
                        category="execution_error",
                        message=str(exc) or exc.__class__.__name__,
                        source="agent_executor",
                        detail=repr(exc),
                    ),
                    "execution_error",
                )
            if failure is not None:
                status, error, reason = failure
                event_type = EventType.RUN_CANCELLED.value if status is RunStatus.CANCELLED else EventType.RUN_FAILED.value
                final_event = emit(event_type, {"reason": reason, "committed": control.commit_started})
                yield final_event, build_failed(status, [error])
                return
            assert outcome is not None

            committed = control.commit_started or outcome.committed
            usage = outcome.usage + control.usage
            outcome_warnings = list(outcome.warnings)
            reason = control.cancel_reason
            if committed and reason is not None and reason != "timeout":
                yield warn(
                    RunError(
                        category="cancel_after_commit",
                        message=f"Cancellation ({reason}) arrived after the run committed; the run completed.",
                        source="kernel",
                        metadata={"reason": reason},
                    )
                ), None

            # 3b. budget check against the run's actual usage.
            if outcome.status is RunStatus.SUCCEEDED:
                budget_error = check_budget(
                    budget,
                    model_calls=usage.model_calls,
                    tool_calls=usage.tool_calls,
                    child_runs=usage.child_runs,
                    tokens=usage.total_tokens,
                )
                if budget_error is not None:
                    if committed:
                        yield warn(budget_error.model_copy(update={"metadata": {**budget_error.metadata, "after_commit": True}})), None
                    else:
                        final_event = emit(EventType.RUN_FAILED.value, {"reason": "budget_exceeded"})
                        yield final_event, build_failed(
                            RunStatus.FAILED, [budget_error], usage=usage, diagnostics=outcome.diagnostics,
                            warnings=outcome_warnings,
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
                if committed:
                    yield warn(error.model_copy(update={"metadata": {**error.metadata, "after_commit": True}})), None
                else:
                    final_event = emit(EventType.RUN_FAILED.value, {"reason": "policy_denied_post_run"})
                    yield final_event, build_failed(
                        RunStatus.FAILED, [*outcome.errors, error], usage=usage, diagnostics=outcome.diagnostics,
                        warnings=outcome_warnings,
                    )
                    return

            # 5. collect result
            if outcome.status is RunStatus.SUCCEEDED:
                final_event = emit(EventType.RUN_COMPLETED.value, {"status": "succeeded", "committed": committed})
                yield final_event, RunResult.succeeded(
                    run_id=request.run_id,
                    agent_id=request.agent_id,
                    parent_run_id=request.parent_run_id,
                    output=outcome.output,
                    usage=usage,
                    diagnostics=outcome.diagnostics,
                    events=list(emitted),
                    metadata=context.metadata,
                    committed=committed,
                    warnings=all_warnings(outcome_warnings),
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
            yield final_event, RunResult.failed(
                run_id=request.run_id,
                agent_id=request.agent_id,
                parent_run_id=request.parent_run_id,
                status=outcome.status,
                errors=errors,
                usage=usage,
                diagnostics=outcome.diagnostics,
                events=list(emitted),
                metadata=context.metadata,
                committed=committed,
                warnings=all_warnings(outcome_warnings),
            )
        finally:
            self._cancellation_tokens.pop(request.run_id, None)
            if session_release is not None:
                control.when_workers_idle(session_release)
