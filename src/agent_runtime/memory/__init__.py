"""agent_runtime.memory — the generic Memory Provider Interface (AR-009).

``MemoryQuery``/``MemoryResult``/``MemoryCandidate`` are pure data;
``MemoryProvider`` is the small retrieve/commit protocol; ``MemoryEvent`` is
the typed shape carried inside the ``MemoryRetrieved``/``MemoryProposed``/
``MemoryCommitted`` events (AR-004) that ``MemoryGateway`` publishes.
``MemoryProviderRegistry`` resolves ``AgentDefinition.memory`` (AR-003) to a
provider, mirroring ``ModelRegistry`` (AR-005). The runtime must operate
with no memory provider installed at all — nothing here is wired into the
kernel automatically. KGK-specific behavior belongs exclusively in
``agent_runtime.adapters.kgk`` (AR-010), never here.
"""

from __future__ import annotations

from agent_runtime.memory.candidate import MemoryCandidate
from agent_runtime.memory.event import MemoryEvent, MemoryEventKind
from agent_runtime.memory.gateway import MemoryGateway
from agent_runtime.memory.provider import MemoryProvider
from agent_runtime.memory.providers import InMemoryMemoryProvider
from agent_runtime.memory.query import MemoryQuery
from agent_runtime.memory.registry import (
    DuplicateMemoryProviderError,
    MemoryProviderNotFoundError,
    MemoryProviderRegistry,
)
from agent_runtime.memory.result import MemoryResult

__all__ = [
    "DuplicateMemoryProviderError",
    "InMemoryMemoryProvider",
    "MemoryCandidate",
    "MemoryEvent",
    "MemoryEventKind",
    "MemoryGateway",
    "MemoryProvider",
    "MemoryProviderNotFoundError",
    "MemoryProviderRegistry",
    "MemoryQuery",
    "MemoryResult",
]
