"""EventType — the standard catalog of event type names (AR-004).

A fixed vocabulary of what "meaningful runtime activity" means, so every
subsystem emits comparable, filterable events instead of inventing its own
ad hoc strings. ``RuntimeEvent.event_type`` (AR-001) deliberately stays a
plain ``str`` field rather than being typed to this enum: the catalog below
is the runtime's own recommended, canonical set — not a closed list nothing
else may ever extend — but every event this runtime itself emits should
come from here.

``str`` mixin: each member IS its own string value, so
``EventType.RUN_STARTED == "RunStarted"`` and set/dict membership checks
against plain strings work without unwrapping ``.value`` first (matching
the ``RunStatus`` pattern from AR-001).
"""

from __future__ import annotations

from enum import Enum


class EventType(str, Enum):
    """The runtime's standard event catalog, grouped by the subsystem that emits each kind."""

    # --- run lifecycle (emitted by the kernel, AR-002) ---
    RUN_STARTED = "RunStarted"
    RUN_COMPLETED = "RunCompleted"
    RUN_FAILED = "RunFailed"
    RUN_CANCELLED = "RunCancelled"
    RUN_QUEUED = "RunQueued"
    COMMIT_STARTED = "CommitStarted"
    RUN_COMMITTED = "RunCommitted"
    RUN_WARNING = "RunWarning"

    # --- executor progress (emitted live through RunControl.emit) ---
    STAGE_STARTED = "StageStarted"
    STAGE_COMPLETED = "StageCompleted"

    # --- context assembly (AR-008) ---
    CONTEXT_REQUESTED = "ContextRequested"
    CONTEXT_ASSEMBLED = "ContextAssembled"

    # --- memory (AR-009 / AR-010) ---
    MEMORY_RETRIEVED = "MemoryRetrieved"
    MEMORY_PROPOSED = "MemoryProposed"
    MEMORY_COMMITTED = "MemoryCommitted"

    # --- model calls (AR-005) ---
    MODEL_REQUESTED = "ModelRequested"
    MODEL_RESPONDED = "ModelResponded"
    MODEL_RETRIED = "ModelRetried"

    # --- embedding calls ---
    EMBEDDING_REQUESTED = "EmbeddingRequested"
    EMBEDDING_RESPONDED = "EmbeddingResponded"

    # --- tool calls (AR-006) ---
    TOOL_REQUESTED = "ToolRequested"
    TOOL_COMPLETED = "ToolCompleted"

    # --- policy (AR-007; also emitted by the kernel today for its own pre-/post-run checkpoints) ---
    POLICY_EVALUATED = "PolicyEvaluated"

    # --- state (AR-011) ---
    STATE_CHANGED = "StateChanged"
