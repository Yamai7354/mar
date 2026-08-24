"""``RetryPolicy`` — deterministic retry decisions for transient failures (AR-013).

Ships the *decision*, not a retry loop: whether to retry, and how long to
wait before the next attempt, are pure, deterministic functions of
``(RunError, attempt)`` — matching the "provides the mechanism, not the
auto-wiring" pattern used throughout this runtime (``PolicyEngine`` decides
allow/deny, it doesn't itself block a call; ``check_budget`` decides
exceeded/not, it doesn't itself stop execution). Whoever makes the actual
call — an ``AgentExecutor`` retrying a model call, a caller looping over
``ToolBus.invoke`` — owns the loop and the ``asyncio.sleep``.

Retry eligibility per the ticket's own rules: a transient failure
(``RunError.retryable=True``, e.g. a model timeout or a tool's own transient
failure) may retry; a policy denial, invalid-schema/validation failure, or
explicit cancellation must never retry, *even if* something mistakenly
marked it ``retryable=True`` — ``non_retryable_categories`` is checked
first and always wins, so callers get defense-in-depth rather than having
to get every ``RunError.retryable`` flag right by hand.
"""

from __future__ import annotations

from agent_runtime.contracts import RunError

DEFAULT_NON_RETRYABLE_CATEGORIES: frozenset[str] = frozenset(
    {"policy_denied", "cancelled", "invalid_arguments", "validation_error"}
)
"""Categories the ticket explicitly calls out as never-retry: policy denial,
explicit cancellation, and deterministic validation/schema failures."""


class RetryPolicy:
    """Deterministic retry decisions: whether to retry, and how long to wait first."""

    def __init__(
        self,
        *,
        max_attempts: int = 3,
        non_retryable_categories: frozenset[str] = DEFAULT_NON_RETRYABLE_CATEGORIES,
        base_delay_seconds: float = 0.5,
        max_delay_seconds: float = 30.0,
    ) -> None:
        self._max_attempts = max_attempts
        self._non_retryable_categories = non_retryable_categories
        self._base_delay_seconds = base_delay_seconds
        self._max_delay_seconds = max_delay_seconds

    def should_retry(self, error: RunError, *, attempt: int) -> bool:
        """Whether attempt number ``attempt`` (the one that just failed with ``error``,
        1-indexed) may be followed by another attempt."""
        if error.category in self._non_retryable_categories:
            return False
        if not error.retryable:
            return False
        return attempt < self._max_attempts

    def next_delay_seconds(self, attempt: int) -> float:
        """Deterministic exponential backoff before the attempt *after* ``attempt``.
        No jitter/randomness — same input always yields the same output, so
        retry timing stays exactly testable."""
        delay = self._base_delay_seconds * (2 ** (attempt - 1))
        return min(delay, self._max_delay_seconds)
