"""Tests for create_runtime_router (AR-016): the non-streaming routes."""

from __future__ import annotations

from fastapi import FastAPI

from agent_runtime.adapters.fastapi import create_runtime_router
from fastapi_doubles import EchoExecutor, FakeAgentResolver, SlowExecutor, build_test_app


def test_health_returns_ok():
    client, _ = build_test_app({})
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_run_echoes_input_and_reports_succeeded():
    client, _ = build_test_app({"echo-agent": EchoExecutor()})
    response = client.post("/runs", json={"agent_id": "echo-agent", "input": {"x": 1}})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["output"] == {"x": 1}
    assert body["run_id"]


def test_create_run_with_missing_agent_id_is_a_validation_error():
    client, _ = build_test_app({})
    response = client.post("/runs", json={"input": {}})
    assert response.status_code == 422  # RunRequest.agent_id is required -- FastAPI/Pydantic validates it


def test_create_run_for_unknown_agent_reports_failed_not_a_500():
    client, _ = build_test_app({})
    response = client.post("/runs", json={"agent_id": "does-not-exist", "input": {}})
    assert response.status_code == 200  # the *HTTP* call succeeded; the *run* failed
    body = response.json()
    assert body["status"] == "failed"
    assert body["errors"][0]["category"] == "agent_not_found"


def test_cancel_returns_false_for_a_run_id_never_seen():
    client, _ = build_test_app({})
    response = client.post("/runs/no-such-run/cancel")
    assert response.status_code == 200
    assert response.json() == {"run_id": "no-such-run", "cancelled": False}


def test_diagnostics_route_returns_404_for_unknown_run_id():
    client, _ = build_test_app({"echo-agent": EchoExecutor()})
    client.post("/runs", json={"run_id": "run-1", "agent_id": "echo-agent"})
    response = client.get("/runs/some-other-run/diagnostics")
    assert response.status_code == 404


def test_diagnostics_route_reconstructs_a_real_run():
    client, _ = build_test_app({"echo-agent": EchoExecutor()})
    client.post("/runs", json={"run_id": "run-1", "agent_id": "echo-agent", "input": {"a": 1}})
    response = client.get("/runs/run-1/diagnostics")
    assert response.status_code == 200
    body = response.json()
    assert body["run_id"] == "run-1"
    assert body["status"] == "succeeded"


def test_diagnostics_route_is_not_registered_without_an_event_source():
    client, _ = build_test_app({"echo-agent": EchoExecutor()}, with_diagnostics=False)
    client.post("/runs", json={"run_id": "run-1", "agent_id": "echo-agent"})
    response = client.get("/runs/run-1/diagnostics")
    assert response.status_code == 404  # no such *route*, distinct from a 404 for an unknown run


def test_router_accepts_a_url_prefix():
    from agent_runtime.kernel import AgentRuntime, InMemoryEventPublisher

    events = InMemoryEventPublisher()
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({}), event_publisher=events)
    router = create_runtime_router(runtime=runtime, prefix="/api/v1")
    app = FastAPI()
    app.include_router(router)

    from fastapi.testclient import TestClient

    client = TestClient(app)
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/health").status_code == 404
