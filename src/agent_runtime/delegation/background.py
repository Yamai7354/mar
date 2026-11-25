"""``BackgroundRuns`` — tracked, bounded, cancellable runs that outlive their caller.

Some work genuinely has an independent lifecycle: it is triggered by a run
but must not delay that run's result (a reflection pass after a turn, say).
``BackgroundRuns`` starts such work as ordinary runs on the same kernel --
same policy, events, budgets, deadlines, and commit semantics -- and keeps
track of it so an application can:

* bound concurrency (``max_active``) and avoid duplicates (``key``);
* cancel by session or entirely (story reset, shutdown);
* wait for in-flight work to settle (``drain``);
* inspect recent outcomes (``recent``).

A background run is linked to the run that triggered it through
``RunRequest.parent_run_id``; it is not awaited by that parent.
"""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from agent_runtime.contracts import RunRequest, RunResult
from agent_runtime.kernel.runtime import AgentRuntime, RunHandle


@dataclass
class BackgroundRecord:
    run_id: str
    agent_id: str
    session_id: str | None
    parent_run_id: str | None
    key: str | None
    status: str = "running"
    committed: bool = False
    errors: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    usage: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "runId": self.run_id,
            "agentId": self.agent_id,
            "sessionId": self.session_id,
            "parentRunId": self.parent_run_id,
            "key": self.key,
            "status": self.status,
            "committed": self.committed,
            "errors": self.errors,
            "warnings": self.warnings,
            "usage": self.usage,
        }


class BackgroundRuns:
    def __init__(self, runtime: AgentRuntime, *, max_active: int | None = None, history: int = 50) -> None:
        self._runtime = runtime
        self._max_active = max_active
        self._active: dict[str, tuple[RunHandle, str | None]] = {}
        self._recent: deque[BackgroundRecord] = deque(maxlen=history)
        self._watchers: set[asyncio.Task[None]] = set()

    def submit(self, request: RunRequest, *, key: str | None = None) -> RunHandle | None:
        """Start ``request`` in the background. Returns None if rejected (duplicate key or at capacity)."""
        if key is not None and any(k == key for _h, k in self._active.values()):
            self._record_rejected(request, key, "duplicate")
            return None
        if self._max_active is not None and len(self._active) >= self._max_active:
            self._record_rejected(request, key, "at_capacity")
            return None
        handle = self._runtime.start(request)
        record = BackgroundRecord(
            run_id=request.run_id,
            agent_id=request.agent_id,
            session_id=request.session_id,
            parent_run_id=request.parent_run_id,
            key=key,
        )
        self._recent.append(record)
        self._active[request.run_id] = (handle, key)
        watcher = asyncio.get_running_loop().create_task(self._watch(handle, record))
        self._watchers.add(watcher)
        watcher.add_done_callback(self._watchers.discard)
        return handle

    def active(self, *, session_id: str | None = None) -> list[RunHandle]:
        handles = [h for h, _k in self._active.values()]
        if session_id is not None:
            handles = [h for h in handles if h.session_id == session_id]
        return handles

    def cancel(self, *, session_id: str | None = None, reason: str = "cancelled") -> int:
        count = 0
        for handle in self.active(session_id=session_id):
            if handle.cancel(reason):
                count += 1
        return count

    async def drain(self, *, timeout: float | None = None) -> bool:
        """Wait until every background run has settled (result + blocking workers). True if all did."""
        handles = self.active()
        if not handles:
            return True
        waiters = [asyncio.ensure_future(h.wait_settled()) for h in handles]
        _done, pending = await asyncio.wait(waiters, timeout=timeout)
        for waiter in pending:
            waiter.cancel()
        return not pending

    def recent(self, *, session_id: str | None = None) -> list[dict[str, Any]]:
        records = list(self._recent)
        if session_id is not None:
            records = [r for r in records if r.session_id == session_id]
        return [r.as_dict() for r in records]

    async def _watch(self, handle: RunHandle, record: BackgroundRecord) -> None:
        try:
            result: RunResult = await handle.result()
            record.status = result.status.value
            record.committed = result.committed
            record.errors = [{"category": e.category, "message": e.message} for e in result.errors]
            record.warnings = [{"category": w.category, "message": w.message} for w in result.warnings]
            record.usage = result.usage.model_dump(mode="json")
        except BaseException as exc:  # noqa: BLE001 - background failures are recorded, never raised
            record.status = "crashed"
            record.errors = [{"category": "crashed", "message": repr(exc)}]
        finally:
            self._active.pop(handle.run_id, None)

    def _record_rejected(self, request: RunRequest, key: str | None, why: str) -> None:
        self._recent.append(
            BackgroundRecord(
                run_id=request.run_id,
                agent_id=request.agent_id,
                session_id=request.session_id,
                parent_run_id=request.parent_run_id,
                key=key,
                status=f"rejected_{why}",
            )
        )
