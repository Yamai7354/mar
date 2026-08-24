"""Tests for check_budget (AR-013)."""

from __future__ import annotations

from agent_runtime.budget import RunBudget, check_budget


def test_no_limits_set_never_violates():
    budget = RunBudget()
    assert check_budget(budget, model_calls=1000, tool_calls=1000, child_runs=1000, tokens=1_000_000) is None


def test_within_every_limit_returns_none():
    budget = RunBudget(max_model_calls=5, max_tool_calls=5, max_child_runs=5, max_tokens=5000)
    assert check_budget(budget, model_calls=5, tool_calls=5, child_runs=5, tokens=5000) is None


def test_exceeding_max_model_calls_reports_that_field():
    budget = RunBudget(max_model_calls=2)
    error = check_budget(budget, model_calls=3)
    assert error is not None
    assert error.category == "budget_exceeded"
    assert error.metadata["limit_field"] == "max_model_calls"
    assert error.metadata["limit"] == 2
    assert error.metadata["actual"] == 3
    assert error.retryable is False


def test_exceeding_max_tool_calls_reports_that_field():
    budget = RunBudget(max_tool_calls=2)
    error = check_budget(budget, tool_calls=3)
    assert error is not None
    assert error.metadata["limit_field"] == "max_tool_calls"


def test_exceeding_max_child_runs_reports_that_field():
    budget = RunBudget(max_child_runs=1)
    error = check_budget(budget, child_runs=2)
    assert error is not None
    assert error.metadata["limit_field"] == "max_child_runs"


def test_exceeding_max_tokens_reports_that_field():
    budget = RunBudget(max_tokens=100)
    error = check_budget(budget, tokens=101)
    assert error is not None
    assert error.metadata["limit_field"] == "max_tokens"


def test_first_violation_in_fixed_order_wins_when_multiple_exceeded():
    budget = RunBudget(max_model_calls=1, max_tool_calls=1, max_child_runs=1, max_tokens=1)
    error = check_budget(budget, model_calls=2, tool_calls=2, child_runs=2, tokens=2)
    assert error is not None
    assert error.metadata["limit_field"] == "max_model_calls"


def test_exactly_at_the_limit_is_not_a_violation():
    budget = RunBudget(max_tool_calls=3)
    assert check_budget(budget, tool_calls=3) is None
