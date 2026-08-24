import pytest
from pydantic import ValidationError

from agent_runtime.contracts import RunError


def test_run_error_minimal_creation_defaults():
    error = RunError(
        error_id="err_1",
        category="tool_failure",
        message="the clock tool timed out",
        source="tool_bus",
    )
    assert error.retryable is False
    assert error.detail is None
    assert error.metadata == {}
    assert error.occurred_at is not None


def test_run_error_is_frozen():
    error = RunError(error_id="err_1", category="x", message="y", source="z")
    with pytest.raises(ValidationError):
        error.retryable = True


def test_run_error_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        RunError(error_id="err_1", category="x", message="y", source="z", vendor_specific_field="nope")
