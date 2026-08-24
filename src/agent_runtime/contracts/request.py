"""RunRequest — the input contract that starts any run."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent_runtime.contracts.ids import new_run_id


class RunRequest(BaseModel):
    """A request to execute a run.

    This is the *only* way work enters the runtime: a top-level user
    request, an agent delegating to a subagent, and a subagent's own
    execution are all represented as a ``RunRequest`` (see
    ``parent_run_id``) rather than separate mechanisms (project
    instructions, rule 7-8).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str = Field(default_factory=new_run_id)
    agent_id: str = Field(min_length=1, description="Identifier of the AgentDefinition to resolve (AR-003).")
    session_id: str | None = Field(
        default=None, description="Conversation/session this run belongs to, if any."
    )
    input: Any = Field(default=None, description="Domain-defined input payload. Opaque to the runtime.")
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Free-form request-level metadata (distinct from RunMetadata, which is runtime-owned bookkeeping attached later).",
    )
    constraints: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Caller-supplied execution constraints (e.g. timeout, token/tool "
            "budgets). Left as a generic mapping in AR-001 rather than a typed "
            "budget model, since AR-013 owns the concrete RunBudget shape; "
            "the kernel interprets these, this contract just carries them."
        ),
    )
    parent_run_id: str | None = Field(
        default=None,
        description="run_id of the parent run, if this request represents a child/subagent run.",
    )

    @model_validator(mode="after")
    def _parent_is_not_self(self) -> "RunRequest":
        if self.parent_run_id is not None and self.parent_run_id == self.run_id:
            raise ValueError("parent_run_id must not equal run_id (a run cannot be its own parent).")
        return self

    def child_request(
        self,
        *,
        agent_id: str,
        input: Any = None,
        session_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        constraints: dict[str, Any] | None = None,
    ) -> "RunRequest":
        """Build a child ``RunRequest`` with ``parent_run_id`` set to this run.

        Convenience for the common subagent-delegation case (AR-014); does
        not itself perform any execution.
        """
        return RunRequest(
            agent_id=agent_id,
            session_id=session_id if session_id is not None else self.session_id,
            input=input,
            metadata=metadata or {},
            constraints=constraints or {},
            parent_run_id=self.run_id,
        )
