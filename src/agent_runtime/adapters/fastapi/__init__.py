"""AR-016: FastAPI Runtime Adapter.

Optional HTTP routes (run / stream / cancel / health / diagnostics) over a
real ``AgentRuntime`` -- the only subpackage in this runtime allowed to
import ``fastapi`` (project rule 18: FastAPI is an adapter, not the
runtime). Every other subpackage remains importable and usable with
``fastapi`` absent; only importing *this specific* subpackage requires it
installed (``pip install agent-runtime[fastapi]``), and does so with a
clear ``FastAPINotInstalledError`` rather than a bare ``ModuleNotFoundError``
if it isn't.

``create_runtime_router(runtime=...)`` returns a plain ``APIRouter`` a
consumer mounts into their own ``FastAPI()`` app -- this module builds no
application of its own, matching the requirement that the core runtime
stay usable from a CLI, tests, a desktop app, another Python package, or a
future UI framework just as easily as from HTTP.
"""

from __future__ import annotations

from agent_runtime.adapters.fastapi.errors import FastAPINotInstalledError
from agent_runtime.adapters.fastapi.models import CancelResponse, HealthResponse
from agent_runtime.adapters.fastapi.router import create_runtime_router

__all__ = [
    "CancelResponse",
    "FastAPINotInstalledError",
    "HealthResponse",
    "create_runtime_router",
]
