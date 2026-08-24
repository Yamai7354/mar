"""RunStatus — the lifecycle states of a single run."""

from __future__ import annotations

from enum import Enum


class RunStatus(str, Enum):
    """Lifecycle status of a run.

    ``str`` mixin keeps this JSON-serializable as a plain string (e.g.
    ``"succeeded"``) without a custom encoder, and lets callers compare
    against string literals in tests and logs.
    """

    PENDING = "pending"
    """Accepted but not yet started."""

    RUNNING = "running"
    """Currently executing."""

    SUCCEEDED = "succeeded"
    """Completed without error."""

    FAILED = "failed"
    """Completed with an unrecoverable error."""

    CANCELLED = "cancelled"
    """Terminated by explicit cancellation before completion."""

    TIMED_OUT = "timed_out"
    """Terminated because a configured timeout elapsed."""

    @property
    def is_terminal(self) -> bool:
        """Whether this status represents a finished run (no further transitions)."""
        return self in _TERMINAL_STATUSES


_TERMINAL_STATUSES = frozenset(
    {
        RunStatus.SUCCEEDED,
        RunStatus.FAILED,
        RunStatus.CANCELLED,
        RunStatus.TIMED_OUT,
    }
)
