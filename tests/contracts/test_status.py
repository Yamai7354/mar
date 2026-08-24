import pytest

from agent_runtime.contracts import RunStatus


@pytest.mark.parametrize(
    "status,expected",
    [
        (RunStatus.PENDING, False),
        (RunStatus.RUNNING, False),
        (RunStatus.SUCCEEDED, True),
        (RunStatus.FAILED, True),
        (RunStatus.CANCELLED, True),
        (RunStatus.TIMED_OUT, True),
    ],
)
def test_is_terminal(status: RunStatus, expected: bool):
    assert status.is_terminal is expected


def test_status_is_plain_string_serializable():
    assert RunStatus.SUCCEEDED.value == "succeeded"
    assert RunStatus.SUCCEEDED == "succeeded"
