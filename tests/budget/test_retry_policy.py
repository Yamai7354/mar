"""Tests for RetryPolicy (AR-013): deterministic retry decisions."""

from __future__ import annotations

from agent_runtime.budget import DEFAULT_NON_RETRYABLE_CATEGORIES, RetryPolicy
from agent_runtime.contracts import RunError


def _error(category: str, *, retryable: bool) -> RunError:
    return RunError(category=category, message="boom", source="test", retryable=retryable)


def test_retryable_transient_error_under_max_attempts_should_retry():
    policy = RetryPolicy(max_attempts=3)
    error = _error("model_timeout", retryable=True)
    assert policy.should_retry(error, attempt=1) is True
    assert policy.should_retry(error, attempt=2) is True


def test_retryable_error_at_max_attempts_should_not_retry():
    policy = RetryPolicy(max_attempts=3)
    error = _error("model_timeout", retryable=True)
    assert policy.should_retry(error, attempt=3) is False


def test_non_retryable_flag_never_retries_regardless_of_category():
    policy = RetryPolicy(max_attempts=5)
    error = _error("model_timeout", retryable=False)
    assert policy.should_retry(error, attempt=1) is False


def test_denylisted_category_never_retries_even_if_marked_retryable():
    policy = RetryPolicy(max_attempts=5)
    for category in DEFAULT_NON_RETRYABLE_CATEGORIES:
        error = _error(category, retryable=True)
        assert policy.should_retry(error, attempt=1) is False, category


def test_ticket_examples_transient_failures_are_retryable_by_flag():
    policy = RetryPolicy(max_attempts=3)
    model_timeout = _error("model_timeout", retryable=True)
    tool_timeout = _error("tool_timeout", retryable=True)
    assert policy.should_retry(model_timeout, attempt=1) is True
    assert policy.should_retry(tool_timeout, attempt=1) is True


def test_ticket_examples_do_not_retry_categories():
    policy = RetryPolicy(max_attempts=5)
    assert policy.should_retry(_error("policy_denied", retryable=True), attempt=1) is False
    assert policy.should_retry(_error("cancelled", retryable=True), attempt=1) is False
    assert policy.should_retry(_error("validation_error", retryable=True), attempt=1) is False


def test_next_delay_seconds_is_deterministic_exponential_backoff():
    policy = RetryPolicy(base_delay_seconds=1.0, max_delay_seconds=100.0)
    assert policy.next_delay_seconds(1) == 1.0
    assert policy.next_delay_seconds(2) == 2.0
    assert policy.next_delay_seconds(3) == 4.0
    assert policy.next_delay_seconds(4) == 8.0


def test_next_delay_seconds_is_capped_at_max_delay():
    policy = RetryPolicy(base_delay_seconds=1.0, max_delay_seconds=5.0)
    assert policy.next_delay_seconds(10) == 5.0


def test_next_delay_seconds_same_attempt_always_same_value():
    policy = RetryPolicy(base_delay_seconds=0.5)
    assert policy.next_delay_seconds(2) == policy.next_delay_seconds(2)
