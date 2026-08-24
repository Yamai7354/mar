"""``Capability`` / ``CapabilitySet`` — what an agent (or a caller) can theoretically
do (AR-007).

Deliberately separate from ``Policy`` (project rule 11: capabilities and
policies are distinct concepts): a capability just names a thing that can be
granted, with no knowledge of when or whether it's actually permitted in a
given context — that decision belongs entirely to ``Policy``/``PolicyEngine``.
Both are pure data with no live objects, so — matching AR-001/AR-006's
"pure data crosses boundaries as Pydantic" pattern — they're frozen Pydantic
models rather than dataclasses.
"""

from __future__ import annotations

from typing import Any, Iterable

from pydantic import BaseModel, ConfigDict, Field


class Capability(BaseModel):
    """A single named thing an agent or caller can be granted.

    Just a description of the capability itself — granting it, and deciding
    what a grant permits, both happen elsewhere (``CapabilitySet`` holds
    grants; ``Policy``/``PolicyEngine`` decide what they permit).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1)
    description: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class CapabilitySet(BaseModel):
    """An immutable set of granted capability names.

    The field is named ``granted`` specifically so it interoperates with
    ``agent_runtime.tools.ToolBus.invoke(granted_capabilities=...)`` without
    either module depending on the other: pass ``capability_set.granted``
    straight through as ToolBus's ``frozenset[str]`` argument.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    granted: frozenset[str] = Field(default_factory=frozenset)

    @classmethod
    def of(cls, *names: str) -> "CapabilitySet":
        """Build a ``CapabilitySet`` from individual capability names."""
        return cls(granted=frozenset(names))

    @classmethod
    def from_capabilities(cls, capabilities: Iterable[Capability]) -> "CapabilitySet":
        """Build a ``CapabilitySet`` from ``Capability`` objects (uses their names)."""
        return cls(granted=frozenset(capability.name for capability in capabilities))

    def has(self, name: str) -> bool:
        return name in self.granted

    def __contains__(self, name: str) -> bool:
        return name in self.granted

    def __len__(self) -> int:
        return len(self.granted)

    def union(self, other: "CapabilitySet") -> "CapabilitySet":
        return CapabilitySet(granted=self.granted | other.granted)
