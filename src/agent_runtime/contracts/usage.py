"""UsageRecord — resource consumption for a run (or aggregated across runs)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class UsageRecord(BaseModel):
    """Resource consumption counters.

    Token/call counts are generic to "talking to a model" and "invoking a
    tool" — not vendor-specific. Anything a particular model or tool
    provider reports beyond these common fields belongs in ``extra`` rather
    than growing this contract, so this stays independent of any SDK.
    """

    model_config = ConfigDict(extra="forbid")

    model_calls: int = Field(default=0, ge=0)
    tool_calls: int = Field(default=0, ge=0)
    child_runs: int = Field(default=0, ge=0)
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    extra: dict[str, Any] = Field(
        default_factory=dict,
        description="Provider-specific usage counters that don't fit the common fields above.",
    )

    @model_validator(mode="after")
    def _total_covers_parts(self) -> "UsageRecord":
        minimum = self.prompt_tokens + self.completion_tokens
        if self.total_tokens < minimum:
            object.__setattr__(self, "total_tokens", minimum)
        return self

    def __add__(self, other: "UsageRecord") -> "UsageRecord":
        """Merge two usage records, e.g. aggregating a child run's usage into its parent."""
        if not isinstance(other, UsageRecord):
            return NotImplemented
        merged_extra = dict(self.extra)
        for key, value in other.extra.items():
            existing = merged_extra.get(key)
            if isinstance(existing, (int, float)) and isinstance(value, (int, float)):
                merged_extra[key] = existing + value
            else:
                merged_extra[key] = value
        return UsageRecord(
            model_calls=self.model_calls + other.model_calls,
            tool_calls=self.tool_calls + other.tool_calls,
            child_runs=self.child_runs + other.child_runs,
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
            extra=merged_extra,
        )
