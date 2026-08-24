"""RunContext — the mutable execution context threaded through a run."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts.metadata import RunMetadata
from agent_runtime.contracts.request import RunRequest
from agent_runtime.contracts.status import RunStatus


class RunContext(BaseModel):
    """The execution context created by the kernel for a single run.

    Unlike ``RunRequest`` (immutable caller input) and ``RunResult``
    (terminal output), ``RunContext`` is the live object threaded through
    execution — the kernel updates ``status`` as the run progresses. It
    intentionally holds only generic, runtime-owned fields; domain/session
    state lives behind a ``StateProvider`` (AR-011), not here (rule 19:
    runtime state and application state stay separate).
    """

    model_config = ConfigDict(extra="allow", validate_assignment=True)

    run_id: str
    agent_id: str
    session_id: str | None = None
    parent_run_id: str | None = None
    request: RunRequest
    status: RunStatus = RunStatus.PENDING
    metadata: RunMetadata = Field(default_factory=RunMetadata)

    @classmethod
    def from_request(cls, request: RunRequest) -> "RunContext":
        """Create the initial ``RunContext`` for a newly-accepted ``RunRequest``."""
        return cls(
            run_id=request.run_id,
            agent_id=request.agent_id,
            session_id=request.session_id,
            parent_run_id=request.parent_run_id,
            request=request,
        )

    def with_status(self, status: RunStatus) -> "RunContext":
        """Return a copy of this context transitioned to ``status``."""
        return self.model_copy(update={"status": status})
