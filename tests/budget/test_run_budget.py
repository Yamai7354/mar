"""Tests for RunBudget and its RunContext threading helpers (AR-013)."""

from __future__ import annotations

from agent_runtime.budget import RunBudget, get_run_budget, with_run_budget
from budget_doubles import make_context


def test_defaults_are_all_unlimited():
    budget = RunBudget()
    assert budget.max_model_calls is None
    assert budget.max_tool_calls is None
    assert budget.max_child_runs is None
    assert budget.max_tokens is None
    assert budget.timeout_seconds is None


def test_from_constraints_with_none_or_empty_returns_unlimited_default():
    assert RunBudget.from_constraints(None) == RunBudget()
    assert RunBudget.from_constraints({}) == RunBudget()


def test_from_constraints_reads_recognized_fields():
    budget = RunBudget.from_constraints(
        {"max_model_calls": 5, "max_tool_calls": 10, "max_child_runs": 2, "max_tokens": 1000, "timeout_seconds": 30.0}
    )
    assert budget.max_model_calls == 5
    assert budget.max_tool_calls == 10
    assert budget.max_child_runs == 2
    assert budget.max_tokens == 1000
    assert budget.timeout_seconds == 30.0


def test_from_constraints_ignores_unrecognized_keys():
    budget = RunBudget.from_constraints({"max_tool_calls": 3, "some_other_tickets_constraint": "value"})
    assert budget.max_tool_calls == 3


def test_from_constraints_leaves_unspecified_fields_unlimited():
    budget = RunBudget.from_constraints({"max_tool_calls": 3})
    assert budget.max_tool_calls == 3
    assert budget.max_model_calls is None
    assert budget.timeout_seconds is None


def test_get_run_budget_returns_unlimited_default_when_none_attached():
    context = make_context()
    assert get_run_budget(context) == RunBudget()


def test_with_run_budget_and_get_run_budget_round_trip():
    context = make_context()
    budget = RunBudget(max_tool_calls=7)
    updated = with_run_budget(context, budget)
    assert get_run_budget(updated) == budget
    # original context is untouched (frozen/copy-on-write)
    assert get_run_budget(context) == RunBudget()
