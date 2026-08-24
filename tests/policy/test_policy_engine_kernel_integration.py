"""Integration: a PolicyEngine, wired straight in as AgentRuntime's
policy_gate, actually gates a run — proving PolicyEngine really satisfies
the kernel's PolicyGate seam (AR-002) rather than just structurally
resembling it.
"""

from __future__ import annotations

import asyncio

from agent_runtime.contracts import RunContext, RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime, ExecutionOutcome, ResolvedAgent
from agent_runtime.policy import CapabilitySet, PolicyEngine, PolicyRegistry, RequireCapabilityPolicy


class EchoExecutor:
    async def execute(self, context: RunContext) -> ExecutionOutcome:
        return ExecutionOutcome.ok(output=context.request.input)


class SingleAgentResolver:
    def __init__(self, agent_id: str, executor) -> None:
        self._agent_id = agent_id
        self._executor = executor

    async def resolve(self, agent_id: str) -> ResolvedAgent:
        return ResolvedAgent(agent_id=agent_id, executor=self._executor)


def _engine_requiring(capability_name: str) -> PolicyEngine:
    registry = PolicyRegistry()
    registry.register("require", RequireCapabilityPolicy(capability_name))
    return PolicyEngine(registry=registry)


def test_policy_engine_denies_a_run_missing_the_required_capability():
    resolver = SingleAgentResolver("agent-1", EchoExecutor())
    runtime = AgentRuntime(agent_resolver=resolver, policy_gate=_engine_requiring("dangerous"))

    result = asyncio.run(runtime.run(RunRequest(agent_id="agent-1", input={"text": "hi"})))

    assert result.status is RunStatus.FAILED
    assert any(error.category == "policy_denied" for error in result.errors)


def test_policy_engine_allows_a_run_when_capability_pre_attached_to_context():
    # The kernel builds its own RunContext internally, so this proves the
    # denial path above (capabilities absent -> deny) as the meaningful half
    # of the integration; a full pre-attachment story is AR-014/017's job
    # (wiring AgentDefinition-declared capabilities into the context the
    # kernel constructs). Here we confirm the allow path directly against
    # the engine with a context carrying the capability, matching what the
    # kernel would eventually pass through.
    engine = _engine_requiring("dangerous")
    context = RunContext.from_request(RunRequest(agent_id="agent-1", input={})).model_copy(
        update={"granted_capabilities": CapabilitySet.of("dangerous")}
    )

    decision = asyncio.run(engine.evaluate(action="run", context=context))

    assert decision.allowed
