"""Cross-contract test: a parent run delegating to multiple children.

Exercises the acceptance criterion "parent/child run lineage can be
represented" across RunRequest -> RunContext -> RunResult together, the way
AR-014 (parent/child execution) will actually use these contracts.
"""

from agent_runtime.contracts import RunContext, RunRequest, RunResult, UsageRecord


def test_parent_and_multiple_children_share_traceable_lineage():
    parent_request = RunRequest(agent_id="planner-agent", session_id="sess_1")
    parent_context = RunContext.from_request(parent_request)

    researcher_request = parent_request.child_request(agent_id="researcher-agent", input={"topic": "a"})
    responder_request = parent_request.child_request(agent_id="responder-agent", input={"topic": "b"})

    child_requests = [researcher_request, responder_request]
    assert all(child.parent_run_id == parent_request.run_id for child in child_requests)
    # children are distinct runs, not aliases of each other or the parent
    assert len({r.run_id for r in [parent_request, *child_requests]}) == 3

    child_results = [
        RunResult.succeeded(
            run_id=child.run_id,
            agent_id=child.agent_id,
            parent_run_id=child.parent_run_id,
            output={"ok": True},
            usage=UsageRecord(model_calls=1),
        )
        for child in child_requests
    ]
    assert all(result.parent_run_id == parent_context.run_id for result in child_results)

    # the parent's usage can be rolled up from its children's usage
    aggregated = sum((r.usage for r in child_results), start=UsageRecord())
    assert aggregated.model_calls == len(child_results)

    parent_result = RunResult.succeeded(
        run_id=parent_request.run_id,
        agent_id=parent_request.agent_id,
        output={"delegated_to": [c.run_id for c in child_requests]},
        usage=aggregated,
    )
    assert parent_result.parent_run_id is None
    assert set(parent_result.output["delegated_to"]) == {r.run_id for r in child_results}
