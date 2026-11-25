"""``RunControl`` — the live, thread-safe control surface of one run.

The kernel creates one ``RunControl`` per run and makes it available to the
executor three ways: as ``context.run_control`` (see ``get_run_control``), as
the ``current_run_control()`` context variable (inherited by tasks and by work
started through ``RunControl.to_thread``), and implicitly through providers
that read that context variable (``MeteredModelProvider`` and friends).

It owns the execution mechanics an application must not reimplement:

* **Cancellation** that works across threads. ``request_cancel`` is safe from
  any thread; ``should_abort`` / ``raise_if_cancelled`` let blocking work
  notice it at safe points.
* **The commit gate.** Applications with durable side effects call
  ``begin_commit()`` immediately before their first durable write. It returns
  ``False`` if cancellation (or the deadline) was already requested, in which
  case the application must not write anything. Once it returns ``True`` the
  kernel stops treating cancellation, deadlines, late budget checks, and
  post-run policy as reasons to fail the run: they become warnings, because
  failing a run whose effects are durable would misreport what happened.
  ``mark_committed()`` records that the commit phase finished.
* **Blocking work.** ``to_thread`` runs a function on the runtime's blocking
  executor, copies the caller's context variables into the worker, and keeps
  track of the worker so the kernel can tell when a cancelled run has really
  stopped. ``run_coroutine`` lets such a worker call async code (a model
  provider, say) back on the run's event loop and wait for it while still
  observing cancellation.
* **Usage metering** (thread-safe accumulation and budget preflight) and a
  **live event sink** so events emitted while the run is executing reach
  ``stream()`` consumers immediately.

Nothing here knows what an application's effects are; the commit gate only
records *when* they become durable.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextvars
import threading
from collections.abc import Callable, Coroutine
from enum import Enum
from typing import Any, TypeVar

from agent_runtime.budget import RunBudget, check_budget
from agent_runtime.contracts import RunContext, RunError, RuntimeEvent, UsageRecord

T = TypeVar("T")

_RUN_CONTROL_ATTR = "run_control"
_current_control: contextvars.ContextVar["RunControl | None"] = contextvars.ContextVar(
    "agent_runtime_run_control", default=None
)


class RunCancelledError(BaseException):
    """Raised inside executor work when the run must stop before committing.

    ``reason`` is ``"timeout"`` when the run's deadline passed, otherwise the
    reason given to ``request_cancel``.

    Like ``asyncio.CancelledError`` it derives from ``BaseException``, so the
    "never let this optional step break the work" ``except Exception`` blocks
    common in application code do not swallow a cancellation.
    """

    def __init__(self, reason: str = "cancelled") -> None:
        super().__init__(reason)
        self.reason = reason


class BudgetExceededError(Exception):
    """Raised by a budget preflight: starting the next call would exceed the run budget."""

    def __init__(self, error: RunError) -> None:
        super().__init__(error.message)
        self.error = error


class CommitState(str, Enum):
    OPEN = "open"
    COMMITTING = "committing"
    COMMITTED = "committed"


def current_run_control() -> "RunControl | None":
    """The ``RunControl`` of the run executing in the current context, if any."""
    return _current_control.get()


def get_run_control(context: RunContext) -> "RunControl | None":
    """Read the ``RunControl`` the kernel attached to ``context``."""
    control = getattr(context, _RUN_CONTROL_ATTR, None)
    return control if isinstance(control, RunControl) else None


def with_run_control(context: RunContext, control: "RunControl") -> RunContext:
    return context.model_copy(update={_RUN_CONTROL_ATTR: control})


_shared_executor: concurrent.futures.ThreadPoolExecutor | None = None
_shared_executor_lock = threading.Lock()


def _default_blocking_executor() -> concurrent.futures.Executor:
    global _shared_executor
    with _shared_executor_lock:
        if _shared_executor is None:
            _shared_executor = concurrent.futures.ThreadPoolExecutor(thread_name_prefix="agent-runtime")
        return _shared_executor


class RunControl:
    """Thread-safe control state for one run. Created by the kernel, never by applications."""

    def __init__(
        self,
        *,
        run_id: str,
        parent_run_id: str | None,
        budget: RunBudget,
        loop: asyncio.AbstractEventLoop,
        token: asyncio.Event,
        sink: Callable[[RuntimeEvent], None],
        blocking_executor: concurrent.futures.Executor | None = None,
        poll_interval: float = 0.05,
    ) -> None:
        self.run_id = run_id
        self.parent_run_id = parent_run_id
        self.budget = budget
        self.loop = loop
        self._token = token
        self._sink = sink
        self._blocking_executor = blocking_executor
        self._poll_interval = poll_interval
        self._lock = threading.Lock()
        self._cancel_reason: str | None = None
        self._commit_state = CommitState.OPEN
        self._usage = UsageRecord()
        self._retries = 0
        self._warnings: list[RunError] = []
        self._workers: set[concurrent.futures.Future[Any]] = set()
        self._idle_callbacks: list[Callable[[], None]] = []

    # -- cancellation ----------------------------------------------------

    def request_cancel(self, reason: str = "cancelled") -> None:
        """Request cancellation. Safe from any thread; the first reason wins."""
        with self._lock:
            if self._cancel_reason is None:
                self._cancel_reason = reason
        self._call_on_loop(self._token.set)

    @property
    def cancel_requested(self) -> bool:
        with self._lock:
            return self._cancel_reason is not None

    @property
    def cancel_reason(self) -> str | None:
        with self._lock:
            return self._cancel_reason

    def should_abort(self) -> bool:
        """True when cancellation was requested and the commit phase has not started."""
        with self._lock:
            return self._cancel_reason is not None and self._commit_state is CommitState.OPEN

    def raise_if_cancelled(self) -> None:
        with self._lock:
            reason = self._cancel_reason if self._commit_state is CommitState.OPEN else None
        if reason is not None:
            raise RunCancelledError(reason)

    # -- commit gate -----------------------------------------------------

    def begin_commit(self) -> bool:
        """Enter the commit phase. Returns False (and changes nothing) if cancellation was requested."""
        with self._lock:
            if self._commit_state is not CommitState.OPEN:
                return True
            if self._cancel_reason is not None:
                return False
            self._commit_state = CommitState.COMMITTING
        self.emit("CommitStarted", {}, source="kernel")
        return True

    def mark_committed(self) -> None:
        with self._lock:
            if self._commit_state is CommitState.COMMITTED:
                return
            self._commit_state = CommitState.COMMITTED
        self.emit("RunCommitted", {}, source="kernel")

    @property
    def commit_state(self) -> CommitState:
        with self._lock:
            return self._commit_state

    @property
    def commit_started(self) -> bool:
        return self.commit_state is not CommitState.OPEN

    @property
    def committed(self) -> bool:
        return self.commit_state is CommitState.COMMITTED

    # -- usage, budget, warnings ------------------------------------------

    def record_usage(self, usage: UsageRecord) -> None:
        with self._lock:
            self._usage = self._usage + usage

    @property
    def usage(self) -> UsageRecord:
        with self._lock:
            return self._usage.model_copy()

    def record_retry(self) -> None:
        with self._lock:
            self._retries += 1

    @property
    def retries(self) -> int:
        with self._lock:
            return self._retries

    def preflight_model_call(self) -> None:
        """Refuse to start another model call that the budget does not allow.

        Raises ``RunCancelledError`` if the run must stop, ``BudgetExceededError``
        if one more call (or the tokens already spent) exceeds the budget.
        """
        self.raise_if_cancelled()
        with self._lock:
            usage = self._usage
        error = check_budget(
            self.budget,
            model_calls=usage.model_calls + 1,
            tokens=usage.total_tokens,
        )
        if error is None and self.budget.max_tokens is not None and usage.total_tokens >= self.budget.max_tokens:
            error = RunError(
                category="budget_exceeded",
                message=f"max_tokens of {self.budget.max_tokens} already used (actual: {usage.total_tokens})",
                source="budget",
                metadata={"limit_field": "max_tokens", "limit": self.budget.max_tokens, "actual": usage.total_tokens},
            )
        if error is not None:
            raise BudgetExceededError(error)

    def add_warning(self, error: RunError) -> None:
        with self._lock:
            self._warnings.append(error)
        self.emit("RunWarning", {"category": error.category, "message": error.message}, source=error.source)

    @property
    def warnings(self) -> list[RunError]:
        with self._lock:
            return list(self._warnings)

    # -- events ----------------------------------------------------------

    def emit(self, event_type: str, payload: dict[str, Any] | None = None, *, source: str = "executor") -> RuntimeEvent:
        """Publish a live event for this run. Safe from any thread."""
        event = RuntimeEvent(
            run_id=self.run_id,
            parent_run_id=self.parent_run_id,
            source=source,
            event_type=event_type,
            payload=payload or {},
        )
        self._call_on_loop(self._sink, event)
        return event

    # -- blocking work ---------------------------------------------------

    async def to_thread(self, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
        """Run ``fn`` on the blocking executor; the worker inherits this context's variables.

        Raises ``RunCancelledError`` immediately if the run must stop. If the
        awaiting task is cancelled, the worker keeps running until it reaches
        a cancellation check; the kernel does not consider the run settled
        until it has.
        """
        self.raise_if_cancelled()
        ctx = contextvars.copy_context()
        executor = self._blocking_executor or _default_blocking_executor()
        future = executor.submit(ctx.run, fn, *args, **kwargs)
        self._track(future)
        result = asyncio.wrap_future(future, loop=self.loop)
        while True:
            cancel_wait = self.loop.create_task(self._token.wait())
            try:
                await asyncio.wait({result, cancel_wait}, return_when=asyncio.FIRST_COMPLETED)
            finally:
                cancel_wait.cancel()
            if result.done():
                return result.result()
            if self.should_abort():
                # Stop waiting. A worker that has not started will not run; one that
                # is running is still tracked, so the kernel knows when it really ends.
                future.cancel()
                result.cancel()
                raise RunCancelledError(self.cancel_reason or "cancelled")
            # Cancellation arrived during the commit phase: the work must finish.
            await asyncio.wait({result})
            return result.result()

    def run_coroutine(self, coro: Coroutine[Any, Any, T]) -> T:
        """From a worker thread: run ``coro`` on the run's loop and wait for it.

        The coroutine runs with the calling thread's context variables. While
        waiting, cancellation is polled; if the run must stop, the coroutine is
        cancelled and ``RunCancelledError`` is raised in the worker.
        """
        if self._on_loop_thread():
            coro.close()
            raise RuntimeError("run_coroutine() must not be called from the run's event loop thread")
        ctx = contextvars.copy_context()
        result: concurrent.futures.Future[T] = concurrent.futures.Future()
        holder: dict[str, asyncio.Task[T]] = {}

        def _start() -> None:
            if result.cancelled():
                coro.close()
                return
            task = self.loop.create_task(coro, context=ctx)
            holder["task"] = task

            def _done(t: asyncio.Task[T]) -> None:
                if result.done():
                    return
                if t.cancelled():
                    result.set_exception(RunCancelledError(self.cancel_reason or "cancelled"))
                elif t.exception() is not None:
                    result.set_exception(t.exception())  # type: ignore[arg-type]
                else:
                    result.set_result(t.result())

            task.add_done_callback(_done)

        self.loop.call_soon_threadsafe(_start)
        while True:
            try:
                return result.result(timeout=self._poll_interval)
            except concurrent.futures.TimeoutError:
                if self.should_abort():
                    def _cancel() -> None:
                        task = holder.get("task")
                        if task is not None:
                            task.cancel()
                        elif not result.done():
                            result.cancel()

                    self.loop.call_soon_threadsafe(_cancel)
                    raise RunCancelledError(self.cancel_reason or "cancelled") from None

    def workers_idle(self) -> bool:
        with self._lock:
            return not self._workers

    def when_workers_idle(self, callback: Callable[[], None]) -> None:
        """Invoke ``callback`` on the loop thread once no worker of this run is running."""
        with self._lock:
            if self._workers:
                self._idle_callbacks.append(callback)
                return
        self._call_on_loop(callback)

    def _track(self, future: concurrent.futures.Future[Any]) -> None:
        with self._lock:
            self._workers.add(future)

        def _finished(f: concurrent.futures.Future[Any]) -> None:
            with self._lock:
                self._workers.discard(f)
                callbacks = self._idle_callbacks if not self._workers else []
                if callbacks:
                    self._idle_callbacks = []
            for cb in callbacks:
                self._call_on_loop(cb)

        future.add_done_callback(_finished)

    # -- helpers ---------------------------------------------------------

    def _on_loop_thread(self) -> bool:
        try:
            return asyncio.get_running_loop() is self.loop
        except RuntimeError:
            return False

    def _call_on_loop(self, fn: Callable[..., Any], *args: Any) -> None:
        if self._on_loop_thread():
            fn(*args)
            return
        try:
            self.loop.call_soon_threadsafe(fn, *args)
        except RuntimeError:
            # Loop closed (process shutting down): nothing left to notify.
            pass


def bind_run_control(control: RunControl) -> contextvars.Context:
    """A copy of the current context with ``control`` set as the current run control."""
    ctx = contextvars.copy_context()
    ctx.run(_current_control.set, control)
    return ctx


class run_control_scope:
    """Context manager setting ``current_run_control()`` for code that is not a kernel task."""

    def __init__(self, control: RunControl | None) -> None:
        self._control = control
        self._token: contextvars.Token[RunControl | None] | None = None

    def __enter__(self) -> RunControl | None:
        self._token = _current_control.set(self._control)
        return self._control

    def __exit__(self, *exc: object) -> None:
        if self._token is not None:
            _current_control.reset(self._token)
