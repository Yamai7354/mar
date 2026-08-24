from agent_runtime.contracts import RunContext, RunRequest, RunStatus


def test_from_request_derives_fields():
    request = RunRequest(agent_id="echo-agent", session_id="sess_1")
    context = RunContext.from_request(request)

    assert context.run_id == request.run_id
    assert context.agent_id == "echo-agent"
    assert context.session_id == "sess_1"
    assert context.parent_run_id is None
    assert context.status is RunStatus.PENDING
    assert context.request == request


def test_from_request_preserves_parent_lineage():
    parent = RunRequest(agent_id="planner-agent")
    child_request = parent.child_request(agent_id="researcher-agent")
    context = RunContext.from_request(child_request)

    assert context.parent_run_id == parent.run_id


def test_with_status_returns_new_transitioned_copy():
    request = RunRequest(agent_id="echo-agent")
    pending = RunContext.from_request(request)
    running = pending.with_status(RunStatus.RUNNING)

    assert pending.status is RunStatus.PENDING  # original untouched
    assert running.status is RunStatus.RUNNING
    assert running.run_id == pending.run_id


def test_context_allows_extension_fields_for_future_tickets():
    # RunContext uses extra="allow" so components added in later tickets
    # (budgets in AR-013, cancellation tokens, etc.) can attach data without
    # forcing a breaking change to this contract.
    request = RunRequest(agent_id="echo-agent")
    context = RunContext.from_request(request)
    extended = context.model_copy(update={"retry_count": 0})
    assert extended.retry_count == 0
