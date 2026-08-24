"""The seams the kernel depends on, injected rather than imported concretely.

Each protocol here is deliberately the smallest interface the kernel itself
needs (project rule 16: small interfaces over large hierarchies). Later
tickets provide the real implementations — AR-003's AgentRegistry satisfies
AgentResolver, AR-007's PolicyEngine satisfies PolicyGate, AR-004's event
bus satisfies EventPublisher — but the kernel never imports those packages
directly (project rule 2: protocols and adapters over direct dependencies).
Tests exercise the kernel entirely with fakes that satisfy these protocols.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import RunContext, RuntimeEvent
from agent_runtime.kernel.execution import ExecutionOutcome


@runtime_checkable
class AgentExecutor(Protocol):
    """Executes a resolved agent for a single run.

    This is the seam later tickets attach real intelligence to: context
    assembly (AR-008), model calls (AR-005), tool execution (AR-006), and
    memory access (AR-009) all happen *inside* concrete implementations of
    this protocol — never inside the kernel (project rule 6).
    """

    async def execute(self, context: RunContext) -> ExecutionOutcome: ...


@dataclass(frozen=True)
class ResolvedAgent:
    """What resolving an agent_id yields: just enough for the kernel to delegate execution.

    Deliberately minimal. AR-003's AgentRegistry/AgentDefinition will be the
    real source of these, translating a full agent configuration (model,
    memory, tools, policies, hooks, capabilities) into something executable
    — the kernel only ever needs the executor itself.
    """

    agent_id: str
    executor: AgentExecutor


class AgentNotFoundError(LookupError):
    """Raised by an AgentResolver when ``agent_id`` has no registered agent."""

    def __init__(self, agent_id: str) -> None:
        super().__init__(f"No agent registered for agent_id={agent_id!r}")
        self.agent_id = agent_id


@runtime_checkable
class AgentResolver(Protocol):
    """Resolves an agent_id to a ResolvedAgent. AR-003's AgentRegistry satisfies this."""

    async def resolve(self, agent_id: str) -> ResolvedAgent: ...


class PolicyDecision(BaseModel):
    """The minimal policy decision shape the kernel needs at its checkpoints.

    AR-007 owns the full Capability/Policy/PolicyEngine system; this is
    deliberately just enough for the kernel's pre-run/post-run gates and is
    expected to be produced by (or adapted from) that engine once it exists.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    allowed: bool
    policy_id: str
    reason: str
    action: str
    metadata: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def allow(
        cls,
        *,
        action: str,
        policy_id: str = "default-allow",
        reason: str = "no policy configured",
        metadata: dict[str, Any] | None = None,
    ) -> "PolicyDecision":
        return cls(allowed=True, policy_id=policy_id, reason=reason, action=action, metadata=metadata or {})

    @classmethod
    def deny(
        cls,
        *,
        action: str,
        policy_id: str,
        reason: str,
        metadata: dict[str, Any] | None = None,
    ) -> "PolicyDecision":
        return cls(allowed=False, policy_id=policy_id, reason=reason, action=action, metadata=metadata or {})


@runtime_checkable
class PolicyGate(Protocol):
    """Evaluates whether an action is permitted at a kernel checkpoint (pre-run, post-run, ...)."""

    async def evaluate(
        self, *, action: str, context: RunContext, metadata: dict[str, Any] | None = None
    ) -> PolicyDecision: ...


@runtime_checkable
class EventPublisher(Protocol):
    """Receives every RuntimeEvent the kernel emits.

    ``agent_runtime.events.EventBus`` (AR-004) is the real implementation —
    it satisfies this protocol while fanning events out to any number of
    subscribers (diagnostics, UI streaming, audit log, memory ingestion) —
    but any object with a matching ``publish`` method works, which is what
    lets the kernel's default (``NullEventPublisher``) and tests' doubles
    stay this minimal.
    """

    def publish(self, event: RuntimeEvent) -> None: ...
