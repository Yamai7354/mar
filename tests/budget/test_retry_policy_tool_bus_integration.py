"""Integration: RetryPolicy driving a real retry loop around ToolBus.invoke (AR-013).

ToolBus (AR-006) itself reports a handler's exception as a non-retryable
``tool_failure`` RunError by default — a conservative, correct choice for a
bus that has no idea whether a given failure was transient, and not
something this ticket changes. A real caller that *does* know more (e.g. an
AgentExecutor recognizing a tool's own "temporarily unavailable" signal)
reclassifies the failure into a ``RunError`` with the right ``category``/
``retryable`` before asking ``RetryPolicy`` for a decision — this test plays
that caller's role, proving ``RetryPolicy`` composes with a real ``ToolBus``
call rather than only ever being exercised against synthetic ``RunError``s.
"""

from __future__ import annotations

from agent_runtime.budget import RetryPolicy
from agent_runtime.contracts import RunError
from agent_runtime.tools import Tool, ToolBus, ToolCall, ToolRegistry, ToolResultStatus
from budget_doubles import make_context


class FlakyThenOkHandler:
    """Raises a transient-looking error twice, then succeeds."""

    def __init__(self, *, fail_times: int) -> None:
        self._remaining_failures = fail_times
        self.calls = 0

    async def __call__(self, arguments, context):
        self.calls += 1
        if self._remaining_failures > 0:
            self._remaining_failures -= 1
            raise TimeoutError("tool temporarily unavailable")
        return {"ok": True}


async def _invoke_with_retry(bus: ToolBus, call: ToolCall, *, context, policy: RetryPolicy) -> tuple[ToolResultStatus, int]:
    attempt = 1
    while True:
        result = await bus.invoke(call, context=context)
        if result.status is ToolResultStatus.SUCCEEDED:
            return result.status, attempt

        # Reclassify: this test's stand-in for an AgentExecutor that recognizes
        # "temporarily unavailable" as transient and retryable, unlike ToolBus's
        # own conservative default.
        reclassified = RunError(category="tool_timeout", message=result.error.message, source="test", retryable=True)
        if not policy.should_retry(reclassified, attempt=attempt):
            return result.status, attempt

        attempt += 1


async def test_retry_policy_allows_a_flaky_tool_to_eventually_succeed():
    handler = FlakyThenOkHandler(fail_times=2)
    registry = ToolRegistry()
    registry.register(Tool(name="flaky", handler=handler))
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="flaky", arguments={})
    policy = RetryPolicy(max_attempts=3, base_delay_seconds=0.0)

    status, attempts = await _invoke_with_retry(bus, call, context=make_context(), policy=policy)

    assert status is ToolResultStatus.SUCCEEDED
    assert attempts == 3
    assert handler.calls == 3


async def test_retry_policy_gives_up_after_max_attempts_still_failing():
    handler = FlakyThenOkHandler(fail_times=5)  # more failures than max_attempts allows
    registry = ToolRegistry()
    registry.register(Tool(name="flaky", handler=handler))
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="flaky", arguments={})
    policy = RetryPolicy(max_attempts=2, base_delay_seconds=0.0)

    status, attempts = await _invoke_with_retry(bus, call, context=make_context(), policy=policy)

    assert status is ToolResultStatus.FAILED
    assert attempts == 2
    assert handler.calls == 2


async def test_toolbus_own_failure_error_defaults_to_non_retryable():
    """Sanity check underpinning the module docstring: ToolBus itself never
    marks a handler's exception retryable — only a caller that reclassifies
    it (as ``_invoke_with_retry`` does above) can make it eligible."""
    handler = FlakyThenOkHandler(fail_times=1)
    registry = ToolRegistry()
    registry.register(Tool(name="flaky", handler=handler))
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="flaky", arguments={})

    result = await bus.invoke(call, context=make_context())

    assert result.status is ToolResultStatus.FAILED
    assert result.error.retryable is False
