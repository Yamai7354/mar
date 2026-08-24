"""Adapter-owned HTTP response models (AR-016).

Everything that *is* a runtime concept (a run, its result, an event, a
diagnostic trace) is represented on the wire by the actual runtime
contract — ``RunRequest``/``RunResult``/``RuntimeEvent``/``RunTrace`` — used
directly as FastAPI request/response models, with no shadow duplicate. The
only models that belong here are things that are genuinely HTTP/ops
concerns the runtime itself has no vocabulary for: liveness, and the
outcome of a cancel request.
"""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """A minimal liveness/readiness signal. Not a runtime contract — health
    is an HTTP/ops concept the runtime itself has no notion of."""

    status: str = "ok"


class CancelResponse(BaseModel):
    """The outcome of a cancel request, wrapping ``AgentRuntime.cancel()``'s
    plain ``bool`` with which run_id it was asked to cancel."""

    run_id: str
    cancelled: bool
