import pytest
from pydantic import ValidationError

from agent_runtime.contracts import RunError, RunResult, RunStatus, UsageRecord


def _error(category: str = "tool_failure") -> RunError:
    return RunError(error_id="err_1", category=category, message="boom", source="tool_bus")


def test_succeeded_factory_builds_valid_result():
    result = RunResult.succeeded(run_id="run_1", output={"answer": 42}, usage=UsageRecord(model_calls=1))
    assert result.status is RunStatus.SUCCEEDED
    assert result.output == {"answer": 42}
    assert result.errors == []
    assert result.usage.model_calls == 1
    assert result.metadata.completed_at is not None


def test_failed_factory_requires_errors():
    with pytest.raises(ValueError):
        RunResult.failed(run_id="run_1", errors=[])


def test_failed_factory_builds_valid_result():
    result = RunResult.failed(run_id="run_1", errors=[_error()])
    assert result.status is RunStatus.FAILED
    assert len(result.errors) == 1


def test_failed_factory_supports_cancelled_and_timed_out():
    cancelled = RunResult.failed(run_id="run_1", errors=[_error("cancelled")], status=RunStatus.CANCELLED)
    assert cancelled.status is RunStatus.CANCELLED

    timed_out = RunResult.failed(run_id="run_1", errors=[_error("timeout")], status=RunStatus.TIMED_OUT)
    assert timed_out.status is RunStatus.TIMED_OUT


def test_direct_construction_enforces_errors_on_failure_status():
    with pytest.raises(ValidationError):
        RunResult(run_id="run_1", status=RunStatus.FAILED, errors=[])


def test_cancelled_without_errors_is_allowed_via_direct_construction():
    # Cancellation is a deliberate, known-cause termination — unlike FAILED/TIMED_OUT
    # it doesn't require a RunError to explain an unexpected fault.
    result = RunResult(run_id="run_1", status=RunStatus.CANCELLED, errors=[])
    assert result.status is RunStatus.CANCELLED


def test_result_round_trips_through_json():
    result = RunResult.succeeded(run_id="run_1", agent_id="echo-agent", output={"text": "hi"})
    restored = RunResult.model_validate_json(result.model_dump_json())
    assert restored == result


def test_result_carries_parent_run_id_for_child_runs():
    result = RunResult.succeeded(run_id="run_child", parent_run_id="run_parent", output=None)
    assert result.parent_run_id == "run_parent"


def test_result_is_frozen():
    result = RunResult.succeeded(run_id="run_1")
    with pytest.raises(ValidationError):
        result.status = RunStatus.FAILED
