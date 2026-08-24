"""AgentDefinition — declarative composition of an agent (AR-003).

An ``AgentDefinition`` assembles an agent from named references to runtime
components (model, memory, tools, policies, hooks, context providers,
capabilities) plus the executable strategy that actually runs it. Unlike
``RunRequest``/``RunResult`` (AR-001), this is not meant to cross a
process/JSON boundary — it carries a live ``AgentExecutor`` object — so it's
a plain frozen dataclass, validated in ``__post_init__``, rather than a
Pydantic model.

Per project rule 5, nothing here (or anywhere in the runtime) branches on a
specific agent id; agents differ only through the data and objects
assembled into a definition like this one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from agent_runtime.kernel.protocols import AgentExecutor


class InvalidAgentDefinitionError(ValueError):
    """Raised when an AgentDefinition is internally inconsistent."""


def _deduped(agent_id: str, field_name: str, values: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        seen.add(value)
    if duplicates:
        raise InvalidAgentDefinitionError(
            f"agent {agent_id!r}: duplicate {field_name} reference(s): {sorted(duplicates)}"
        )
    return values


@dataclass(frozen=True)
class AgentDefinition:
    """A modular composition of an agent, resolved and executed through the kernel.

    ``id`` is what a ``RunRequest.agent_id`` must match to select this
    agent. Every component reference below (``model``, ``memory``,
    ``tools``, ``policies``, ``hooks``, ``context_providers``,
    ``capabilities``) is a plain string id, resolved elsewhere by the
    registry that owns that component kind (AR-005's ModelRegistry, AR-006's
    ToolRegistry, AR-007's PolicyEngine/CapabilitySet, AR-008's context
    pipeline, AR-009/010's memory provider, AR-012's hook system).
    ``AgentDefinition`` itself never resolves them — it only declares which
    ones this agent uses; ``AgentRegistry`` can optionally check these
    references against known-id catalogs (see ``registry.py``).

    ``execution_strategy`` is the one live object required to actually run
    an agent today, ahead of those tickets landing: the ``AgentExecutor``
    (AR-002) the kernel will call. Once AR-005..AR-009/AR-012 exist, a
    project can build ``execution_strategy`` by composing them (a "real"
    planner assembling context, calling a model, invoking tools); until
    then, callers supply their own.

    Example (matches the ticket's target shape)::

        AgentDefinition(
            id="example-agent",
            execution_strategy=my_executor,
            model="local-model",
            memory="kgk",
            tools=["clock"],
            policies=["tool_permissions"],
        )
    """

    id: str
    execution_strategy: AgentExecutor
    model: str | None = None
    memory: str | None = None
    tools: tuple[str, ...] = field(default_factory=tuple)
    policies: tuple[str, ...] = field(default_factory=tuple)
    hooks: tuple[str, ...] = field(default_factory=tuple)
    context_providers: tuple[str, ...] = field(default_factory=tuple)
    capabilities: tuple[str, ...] = field(default_factory=tuple)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # Accept plain lists (as in the example above) but store immutable tuples.
        object.__setattr__(self, "tools", tuple(self.tools))
        object.__setattr__(self, "policies", tuple(self.policies))
        object.__setattr__(self, "hooks", tuple(self.hooks))
        object.__setattr__(self, "context_providers", tuple(self.context_providers))
        object.__setattr__(self, "capabilities", tuple(self.capabilities))

        if not self.id or not self.id.strip():
            raise InvalidAgentDefinitionError("AgentDefinition.id must be a non-empty string.")
        if not isinstance(self.execution_strategy, AgentExecutor):
            raise InvalidAgentDefinitionError(
                f"agent {self.id!r}: execution_strategy must implement AgentExecutor "
                "(an async execute(context) method)."
            )
        for field_name in ("tools", "policies", "hooks", "context_providers", "capabilities"):
            _deduped(self.id, field_name, getattr(self, field_name))

    def component_references(self) -> dict[str, tuple[str, ...]]:
        """Every named-reference field, grouped by component kind.

        Used by ``AgentRegistry`` to validate references against optional
        known-id catalogs; fields left unset (``model``/``memory`` of
        ``None``) are omitted rather than reported as empty.
        """
        refs: dict[str, tuple[str, ...]] = {
            "tools": self.tools,
            "policies": self.policies,
            "hooks": self.hooks,
            "context_providers": self.context_providers,
            "capabilities": self.capabilities,
        }
        if self.model is not None:
            refs["model"] = (self.model,)
        if self.memory is not None:
            refs["memory"] = (self.memory,)
        return refs
