"""``ContextFragment`` — one piece of assembled context (AR-008).

Pure data — a ``ContextProvider`` returns these, a ``ContextPipeline``
concatenates them, and whatever an ``AgentExecutor`` builds from them (a
prompt, a structured message list, ...) is free to interpret ``content`` and
``kind`` however it needs — so, matching AR-001/AR-005/AR-006's pattern for
pure data, this is a frozen Pydantic model rather than a dataclass.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ContextFragment(BaseModel):
    """A single named, ordered piece of context contributed by one provider.

    ``source`` names the ``ContextProvider`` (by its registered name) that
    produced this fragment, preserving provenance the same way every other
    part of this runtime does (project rule 14). ``content`` is opaque to
    the pipeline itself, exactly like ``RunRequest.input`` — this contract
    doesn't presume a prompt format, a message shape, or a specific model's
    conventions.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: str = Field(min_length=1)
    kind: str = Field(description="e.g. 'system', 'identity', 'conversation'. See ContextKind for the standard vocabulary.")
    content: Any = None
    priority: int = Field(default=0, description="Lower sorts first; ties preserve provider/assembly order.")
    metadata: dict[str, Any] = Field(default_factory=dict)
