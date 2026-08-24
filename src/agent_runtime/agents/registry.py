"""AgentRegistry — resolves agent_id to a ResolvedAgent for the kernel (AR-003).

Implements the kernel's ``AgentResolver`` protocol (``kernel/protocols.py``)
directly, so an ``AgentRegistry`` instance can be passed straight in as
``AgentRuntime(agent_resolver=...)``. This module imports the kernel's
protocol/exception types it implements — the expected dependency direction
(project rule 2): the kernel defines the seam it needs, this module
provides a concrete implementation of it. The kernel never imports
``agent_runtime.agents``.

Per project rule 5, resolution is a plain dict lookup by id; there is no
branching on a specific agent_id anywhere in this module.
"""

from __future__ import annotations

from collections.abc import Iterable

from agent_runtime.agents.definition import AgentDefinition
from agent_runtime.kernel.protocols import AgentNotFoundError, ResolvedAgent

_COMPONENT_KINDS = ("model", "memory", "tools", "policies", "hooks", "context_providers", "capabilities")


class DuplicateAgentError(ValueError):
    """Raised when registering an agent_id that is already registered (and replace=False)."""

    def __init__(self, agent_id: str) -> None:
        super().__init__(f"agent_id={agent_id!r} is already registered.")
        self.agent_id = agent_id


class UnknownComponentReferenceError(ValueError):
    """Raised when an AgentDefinition references a component id outside a supplied known-id catalog."""

    def __init__(self, agent_id: str, component_kind: str, unknown_refs: tuple[str, ...]) -> None:
        super().__init__(f"agent {agent_id!r} references unknown {component_kind} id(s): {list(unknown_refs)}")
        self.agent_id = agent_id
        self.component_kind = component_kind
        self.unknown_refs = unknown_refs


class AgentRegistry:
    """Holds ``AgentDefinition``s and resolves ``agent_id -> ResolvedAgent`` for the kernel.

    Registration is the only mutation path; ``resolve`` does a live lookup,
    so agents may be registered (or replaced) after an ``AgentRuntime`` is
    already constructed and running — no runtime modification is needed to
    add or reconfigure an agent (AR-003 acceptance criteria).

    Optional ``known_*`` catalogs let a consuming project catch typo'd
    component references at registration time (a set of valid ids per
    component kind). Without a catalog for a given kind, references of that
    kind aren't checked here — the real check happens once AR-005/006/007/
    008/009/012 resolve them for real; this registry can't validate against
    an inventory that doesn't exist yet.
    """

    def __init__(
        self,
        *,
        known_models: Iterable[str] | None = None,
        known_memory_providers: Iterable[str] | None = None,
        known_tools: Iterable[str] | None = None,
        known_policies: Iterable[str] | None = None,
        known_hooks: Iterable[str] | None = None,
        known_context_providers: Iterable[str] | None = None,
        known_capabilities: Iterable[str] | None = None,
    ) -> None:
        self._definitions: dict[str, AgentDefinition] = {}
        catalogs = {
            "model": known_models,
            "memory": known_memory_providers,
            "tools": known_tools,
            "policies": known_policies,
            "hooks": known_hooks,
            "context_providers": known_context_providers,
            "capabilities": known_capabilities,
        }
        self._catalogs: dict[str, set[str] | None] = {
            kind: (set(values) if values is not None else None) for kind, values in catalogs.items()
        }

    def register(self, definition: AgentDefinition, *, replace: bool = False) -> None:
        """Register ``definition``.

        Raises ``DuplicateAgentError`` if ``definition.id`` is already
        registered and ``replace`` is False, or ``UnknownComponentReferenceError``
        if any of its component references fall outside a configured catalog.
        """
        if not replace and definition.id in self._definitions:
            raise DuplicateAgentError(definition.id)
        self._validate_component_references(definition)
        self._definitions[definition.id] = definition

    def unregister(self, agent_id: str) -> None:
        """Remove an agent if present; a no-op if it wasn't registered."""
        self._definitions.pop(agent_id, None)

    def get(self, agent_id: str) -> AgentDefinition:
        """Return the registered definition for ``agent_id``, or raise ``AgentNotFoundError``."""
        try:
            return self._definitions[agent_id]
        except KeyError:
            raise AgentNotFoundError(agent_id) from None

    def list_agents(self) -> tuple[AgentDefinition, ...]:
        """All currently registered definitions, in registration order."""
        return tuple(self._definitions.values())

    def __contains__(self, agent_id: str) -> bool:
        return agent_id in self._definitions

    def __len__(self) -> int:
        return len(self._definitions)

    async def resolve(self, agent_id: str) -> ResolvedAgent:
        """Satisfies the kernel's ``AgentResolver`` protocol (AR-002)."""
        definition = self.get(agent_id)
        return ResolvedAgent(agent_id=definition.id, executor=definition.execution_strategy)

    def _validate_component_references(self, definition: AgentDefinition) -> None:
        references = definition.component_references()
        for kind in _COMPONENT_KINDS:
            catalog = self._catalogs.get(kind)
            if catalog is None:
                continue
            refs = references.get(kind, ())
            unknown = tuple(sorted(set(refs) - catalog))
            if unknown:
                raise UnknownComponentReferenceError(definition.id, kind, unknown)
