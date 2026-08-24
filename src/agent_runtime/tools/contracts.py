"""ToolCall / ToolResult / ToolResultStatus — the tool invocation contracts (AR-006).

Pure data — unlike ``Tool`` (``tool.py``), which carries a live handler —
so these cross the same kind of boundary ``RunRequest``/``RunResult`` do
and are Pydantic models like the rest of AR-001's contracts.
``ToolResult`` reuses ``RunError`` for failures rather than inventing a
parallel error shape, so a tool failure looks exactly like any other
structured runtime error and rolls up the same way.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import RunError, UsageRecord
from agent_runtime.tools.ids import new_call_id


class ToolResultStatus(str, Enum):
    """Where a tool call ended up.

    Every non-``SUCCEEDED`` value names exactly which ``ToolBus`` pipeline
    stage stopped it, matching AR-006's stated execution flow one-to-one —
    so the status alone tells you whether a call never ran (``NOT_FOUND``,
    ``INVALID_ARGUMENTS``, ``UNAUTHORIZED``, ``DENIED``, ``CANCELLED``,
    ``BUDGET_EXCEEDED``) or ran and failed (``FAILED``).
    """

    SUCCEEDED = "succeeded"
    NOT_FOUND = "not_found"
    INVALID_ARGUMENTS = "invalid_arguments"
    UNAUTHORIZED = "unauthorized"
    DENIED = "denied"
    CANCELLED = "cancelled"
    BUDGET_EXCEEDED = "budget_exceeded"
    FAILED = "failed"

    @property
    def is_success(self) -> bool:
        return self is ToolResultStatus.SUCCEEDED


class ToolCall(BaseModel):
    """A request to invoke a specific tool with specific arguments."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str = Field(default_factory=new_call_id)
    tool_name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    run_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    """The outcome of a ``ToolCall``, returned by ``ToolBus.invoke`` — always this same shape,
    whatever pipeline stage it came back from."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str
    tool_name: str
    status: ToolResultStatus
    output: Any = None
    error: RunError | None = None
    usage: UsageRecord = Field(default_factory=UsageRecord)
    metadata: dict[str, Any] = Field(default_factory=dict)
