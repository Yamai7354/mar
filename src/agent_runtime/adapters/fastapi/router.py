"""``create_runtime_router`` — reusable FastAPI route helpers over a real AgentRuntime (AR-016).

Project rule 18 ("FastAPI is an adapter, not the runtime") taken literally:
this module provides a *router factory*, not an application. A consumer
builds its own ``FastAPI()`` app (with its own auth, CORS, versioning,
whatever else it needs) and mounts ``create_runtime_router(runtime=...)``
into it — the same shape a CLI, a test, or a desktop app would use to drive
the identical ``AgentRuntime`` instance, just over HTTP instead of a direct
call. Nothing in ``agent_runtime.kernel`` (or any other core subpackage)
knows this module exists.

Every route body is a thin translation, never new execution logic
(acceptance criterion: "streaming uses runtime events/output rather than
custom execution logic"): ``POST /runs`` calls ``runtime.run()``,
``POST /runs/stream`` calls ``runtime.stream()`` and re-encodes whatever it
yields as Server-Sent Events, ``POST /runs/{run_id}/cancel`` calls
``runtime.cancel()``, and the optional ``GET /runs/{run_id}/diagnostics``
calls AR-015's ``build_run_trace`` over the event history the router was
given. Requests and responses use the real runtime contracts directly
(``RunRequest`` as the request body, ``RunResult``/``RuntimeEvent``/
``RunTrace`` as response models) rather than a shadow duplicate set of HTTP
models — "HTTP request models translate cleanly to runtime contracts"
because, wherever possible, they simply *are* the runtime contracts.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from agent_runtime.adapters.fastapi.errors import FastAPINotInstalledError
from agent_runtime.adapters.fastapi.models import CancelResponse, HealthResponse
from agent_runtime.contracts import RunRequest, RunResult, RuntimeEvent
from agent_runtime.diagnostics import RunTrace, build_run_trace
from agent_runtime.kernel import AgentRuntime

if TYPE_CHECKING:  # pragma: no cover - typing only, never imported at runtime for this check
    from fastapi import APIRouter

try:
    from fastapi import APIRouter, HTTPException
    from fastapi.responses import StreamingResponse
except ImportError as exc:
    raise FastAPINotInstalledError(
        "the `fastapi` package is not installed; install it via "
        "`pip install agent-runtime[fastapi]` to use agent_runtime.adapters.fastapi."
    ) from exc


@runtime_checkable
class _EventSource(Protocol):
    """Minimal structural protocol for whatever the router was given to read
    event history from -- matches ``InMemoryEventPublisher`` (AR-002)
    without requiring it specifically, so a consumer's own event store
    works too, as long as it exposes an ``.events`` list."""

    events: list[RuntimeEvent]


def create_runtime_router(
    *,
    runtime: AgentRuntime,
    event_source: _EventSource | None = None,
    prefix: str = "",
) -> "APIRouter":
    """Build an ``APIRouter`` exposing ``runtime`` over HTTP.

    ``event_source`` is optional and only needed for the diagnostics route
    (``GET /runs/{run_id}/diagnostics``) — anything exposing an ``.events``
    list of ``RuntimeEvent`` works, e.g. an ``InMemoryEventPublisher`` passed
    as the same ``event_publisher`` the ``runtime`` itself was constructed
    with. When omitted, the diagnostics route is not registered at all,
    rather than registered and always failing.
    """
    router = APIRouter(prefix=prefix)

    @router.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse()

    @router.post("/runs", response_model=RunResult)
    async def create_run(request: RunRequest) -> RunResult:
        return await runtime.run(request)

    @router.post("/runs/stream")
    async def stream_run(request: RunRequest) -> StreamingResponse:
        async def event_source() -> AsyncIterator[str]:
            async for event in runtime.stream(request):
                yield f"event: {event.event_type}\ndata: {event.model_dump_json()}\n\n"

        return StreamingResponse(event_source(), media_type="text/event-stream")

    @router.post("/runs/{run_id}/cancel", response_model=CancelResponse)
    async def cancel_run(run_id: str) -> CancelResponse:
        cancelled = runtime.cancel(run_id)
        return CancelResponse(run_id=run_id, cancelled=cancelled)

    if event_source is not None:

        @router.get("/runs/{run_id}/diagnostics", response_model=RunTrace)
        async def run_diagnostics(run_id: str) -> RunTrace:
            try:
                return build_run_trace(event_source.events, root_run_id=run_id)
            except ValueError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc

    return router
