"""``MemoryQuery`` — a request to retrieve previously stored memories (AR-009)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MemoryQuery(BaseModel):
    """A generic memory retrieval request.

    Deliberately unopinionated about *how* matching happens (vector
    similarity, keyword search, graph traversal, ...) — that's entirely a
    ``MemoryProvider`` implementation's concern, kept out of this contract
    the same way ``ModelRequest`` (AR-005) stays vendor-neutral.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str | None = Field(default=None, description="Free-form query text, if any.")
    top_k: int = Field(default=10, ge=1)
    filters: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
