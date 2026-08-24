import pytest
from pydantic import ValidationError

from agent_runtime.contracts import RunRequest


def test_minimal_creation_generates_run_id():
    request = RunRequest(agent_id="echo-agent")
    assert request.run_id.startswith("run_")
    assert request.session_id is None
    assert request.input is None
    assert request.metadata == {}
    assert request.constraints == {}
    assert request.parent_run_id is None


def test_agent_id_is_required_and_non_empty():
    with pytest.raises(ValidationError):
        RunRequest(agent_id="")
    with pytest.raises(ValidationError):
        RunRequest()  # missing agent_id entirely


def test_full_creation_round_trips_through_json():
    request = RunRequest(
        agent_id="researcher-agent",
        session_id="sess_1",
        input={"query": "modular agent runtimes"},
        metadata={"origin": "cli"},
        constraints={"timeout_seconds": 30},
    )
    raw = request.model_dump_json()
    restored = RunRequest.model_validate_json(raw)
    assert restored == request


def test_request_is_immutable():
    request = RunRequest(agent_id="echo-agent")
    with pytest.raises(ValidationError):
        request.agent_id = "other-agent"


def test_request_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        RunRequest(agent_id="echo-agent", mina_character_id="mina")  # project-specific field must not fit


def test_run_cannot_be_its_own_parent():
    with pytest.raises(ValidationError):
        RunRequest(run_id="run_self", agent_id="echo-agent", parent_run_id="run_self")


def test_child_request_carries_parent_lineage():
    parent = RunRequest(agent_id="planner-agent", session_id="sess_1", input={"goal": "research"})
    child = parent.child_request(agent_id="researcher-agent", input={"topic": "agent runtimes"})

    assert child.parent_run_id == parent.run_id
    assert child.run_id != parent.run_id
    assert child.session_id == parent.session_id  # inherited by default


def test_child_request_can_override_session_id():
    parent = RunRequest(agent_id="planner-agent", session_id="sess_1")
    child = parent.child_request(agent_id="researcher-agent", session_id="sess_2")
    assert child.session_id == "sess_2"
