"""Tests for as_execution_outcome (AR-014)."""

from __future__ import annotations

from agent_runtime.contracts import RunError, RunResult, RunStatus
from agent_runtime.delegation import ChildRunOutcome, as_execution_outcome


def test_carries_forward_the_childs_errors_status_and_usage():
    result = RunResult.failed(
        run_id="child-1",
        errors=[RunError(category="domain_error", message="boom", source="fake_child_agent")],
        status=RunStatus.FAILED,
    )
    outcome = ChildRunOutcome(result=result, contained=False)

    execution_outcome = as_execution_outcome(outcome)

    assert execution_outcome.status is RunStatus.FAILED
    assert execution_outcome.errors == result.errors
    assert execution_outcome.usage == result.usage
    assert execution_outcome.diagnostics["failed_child_run_id"] == "child-1"


def test_synthesizes_an_error_if_the_child_somehow_reported_none():
    # RunResult itself requires >=1 error for FAILED/TIMED_OUT, but CANCELLED
    # may have zero via direct construction (per AR-001) -- exercise that path.
    result = RunResult(run_id="child-1", status=RunStatus.CANCELLED)
    outcome = ChildRunOutcome(result=result, contained=False)

    execution_outcome = as_execution_outcome(outcome)

    assert len(execution_outcome.errors) == 1
    assert execution_outcome.errors[0].category == "child_run_failed"
    assert "child-1" in execution_outcome.errors[0].message
