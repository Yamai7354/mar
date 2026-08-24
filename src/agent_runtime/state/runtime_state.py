"""``RuntimeState`` — the runtime's own progress state for a run (AR-011).

Project rule 19: runtime state and application/domain state stay separate.
``RuntimeState`` is entirely runtime-owned (step count, retries, tool/model
call counts, cancellation) — never application data like "character mood"
or "relationship trust", which belongs behind ``StateProvider``
(``provider.py``) instead, supplied entirely by the consuming project.

Distinct from ``UsageRecord`` (AR-001, the final rollup attached to a
``RunResult``) and ``RunMetadata`` (AR-001, timestamps/provenance):
``RuntimeState`` is a live, in-progress snapshot an ``AgentExecutor`` reads
and updates *while* a run is executing, threaded through ``RunContext`` the
same way AR-002's ``cancellation_token`` is — attached dynamically via
``context.model_copy(update={...})`` rather than growing AR-001's core
contract (the "dynamic RunContext attribute" pattern used throughout this
runtime). It is not persisted anywhere by the runtime itself and does not
survive past the run it belongs to; state that must outlive a single run
belongs behind ``StateProvider``.

``child_run_count`` (added in AR-013) follows the same shape as the other
counters, so ``agent_runtime.budget.check_budget`` can enforce
``RunBudget.max_child_runs`` the same way it enforces the tool/model/token
budgets, ahead of AR-014 actually wiring up child-run spawning.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import RunContext

_RUNTIME_STATE_ATTR = "runtime_state"


class RuntimeState(BaseModel):
    """The runtime's own in-progress state for a single run.

    Every mutator method returns a new, updated copy (frozen model,
    matching ``RunMetadata.started()``/``.completed()``'s copy-on-write
    pattern) rather than mutating in place.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    step: int = Field(default=0, ge=0)
    retries: int = Field(default=0, ge=0)
    tool_call_count: int = Field(default=0, ge=0)
    model_call_count: int = Field(default=0, ge=0)
    token_count: int = Field(default=0, ge=0)
    child_run_count: int = Field(
        default=0, ge=0, description="Child runs spawned so far this run (AR-013's budget checks; AR-014 spawns them)."
    )
    cancelled: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)

    def advance_step(self) -> "RuntimeState":
        return self.model_copy(update={"step": self.step + 1})

    def record_retry(self) -> "RuntimeState":
        return self.model_copy(update={"retries": self.retries + 1})

    def record_tool_call(self) -> "RuntimeState":
        return self.model_copy(update={"tool_call_count": self.tool_call_count + 1})

    def record_model_call(self, *, tokens: int = 0) -> "RuntimeState":
        return self.model_copy(
            update={"model_call_count": self.model_call_count + 1, "token_count": self.token_count + tokens}
        )

    def record_child_run(self) -> "RuntimeState":
        return self.model_copy(update={"child_run_count": self.child_run_count + 1})

    def mark_cancelled(self) -> "RuntimeState":
        if self.cancelled:
            return self
        return self.model_copy(update={"cancelled": True})


def get_runtime_state(context: RunContext) -> RuntimeState:
    """Read the ``RuntimeState`` attached to ``context``, or a fresh one if none is attached yet."""
    state = getattr(context, _RUNTIME_STATE_ATTR, None)
    if not isinstance(state, RuntimeState):
        return RuntimeState()
    return state


def with_runtime_state(context: RunContext, state: RuntimeState) -> RunContext:
    """Return a copy of ``context`` with ``state`` attached as its ``RuntimeState``."""
    return context.model_copy(update={_RUNTIME_STATE_ATTR: state})
