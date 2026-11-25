import pytest

from agent_runtime.events import EventType

TICKET_EVENT_NAMES = (
    "RunStarted",
    "RunCompleted",
    "RunFailed",
    "RunCancelled",
    "ContextRequested",
    "ContextAssembled",
    "MemoryRetrieved",
    "MemoryProposed",
    "MemoryCommitted",
    "ModelRequested",
    "ModelResponded",
    "ToolRequested",
    "ToolCompleted",
    "PolicyEvaluated",
    "StateChanged",
)

# Execution-control events added with the run-control/commit-gate work.
EXECUTION_CONTROL_EVENT_NAMES = (
    "RunQueued",
    "CommitStarted",
    "RunCommitted",
    "RunWarning",
    "StageStarted",
    "StageCompleted",
    "ModelRetried",
    "EmbeddingRequested",
    "EmbeddingResponded",
)


def test_catalog_covers_every_event_named_in_the_ticket():
    catalog_values = {member.value for member in EventType}
    assert catalog_values == set(TICKET_EVENT_NAMES) | set(EXECUTION_CONTROL_EVENT_NAMES)


@pytest.mark.parametrize("name", TICKET_EVENT_NAMES)
def test_each_ticket_event_name_is_constructible_from_its_string(name: str):
    assert EventType(name).value == name


def test_members_compare_equal_to_plain_strings():
    assert EventType.RUN_STARTED == "RunStarted"
    assert "RunStarted" in {EventType.RUN_STARTED}


def test_members_work_directly_in_a_set_of_plain_strings_for_filtering():
    interesting = {EventType.MEMORY_PROPOSED, EventType.MEMORY_COMMITTED}
    assert "MemoryProposed" in interesting
    assert "ModelRequested" not in interesting
