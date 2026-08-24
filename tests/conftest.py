import pytest

from agent_runtime.contracts import RunRequest


@pytest.fixture
def parent_request() -> RunRequest:
    return RunRequest(agent_id="planner-agent", input={"goal": "research topic X"})
