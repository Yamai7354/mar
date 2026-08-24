"""Tests for ChildRunOutcome (AR-014)."""

from __future__ import annotations

from agent_runtime.contracts import RunResult, RunStatus
from agent_runtime.delegation import ChildRunOutcome


def _result(status: RunStatus) -> RunResult:
    if status is RunStatus.SUCCEEDED:
        return RunResult.succeeded(run_id="child-1", output="ok")
    from agent_runtime.contracts import RunError

    return RunResult.failed(
        run_id="child-1", errors=[RunError(category="domain_error", message="boom", source="test")], status=status
    )


def test_successful_child_is_never_failed_and_not_contained():
    outcome = ChildRunOutcome(result=_result(RunStatus.SUCCEEDED), contained=False)
    assert outcome.failed_and_not_contained is False


def test_failed_and_contained_is_not_failed_and_not_contained():
    outcome = ChildRunOutcome(result=_result(RunStatus.FAILED), contained=True)
    assert outcome.failed_and_not_contained is False


def test_failed_and_uncontained_is_failed_and_not_contained():
    outcome = ChildRunOutcome(result=_result(RunStatus.FAILED), contained=False)
    assert outcome.failed_and_not_contained is True


def test_contained_defaults_to_false():
    outcome = ChildRunOutcome(result=_result(RunStatus.SUCCEEDED))
    assert outcome.contained is False
