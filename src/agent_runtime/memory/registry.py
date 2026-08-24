"""``MemoryProviderRegistry`` — holds named ``MemoryProvider``s (AR-009).

Mirrors ``ModelRegistry`` (AR-005) rather than the tuple-of-names
registries (``ToolRegistry``/``PolicyRegistry``/``ContextProviderRegistry``):
``AgentDefinition.memory`` (AR-003), like ``AgentDefinition.model``, is a
single optional id, not a list — an agent has at most one memory provider.
Matches ``AgentRegistry``'s ``known_memory_providers`` catalog.
"""

from __future__ import annotations

from agent_runtime.memory.provider import MemoryProvider


class MemoryProviderNotFoundError(LookupError):
    """Raised when a memory provider id is not registered."""


class DuplicateMemoryProviderError(ValueError):
    """Raised when registering a memory provider id that is already
    registered (unless ``replace=True``)."""


class MemoryProviderRegistry:
    """An in-memory catalog of ``MemoryProvider``s, keyed by id."""

    def __init__(self) -> None:
        self._providers: dict[str, MemoryProvider] = {}

    def register(self, memory_id: str, provider: MemoryProvider, *, replace: bool = False) -> None:
        """Register ``provider`` under ``memory_id``.

        Raises ``ValueError`` for an empty id, ``TypeError`` if ``provider``
        doesn't structurally satisfy ``MemoryProvider``, or
        ``DuplicateMemoryProviderError`` if the id is already registered and
        ``replace`` is False.
        """
        if not memory_id or not memory_id.strip():
            raise ValueError("memory_id must be a non-empty string.")
        if not isinstance(provider, MemoryProvider):
            raise TypeError(
                f"provider for memory_id={memory_id!r} must implement MemoryProvider "
                "(async retrieve(query, context=...) and commit(candidate, context=...) methods)."
            )
        if not replace and memory_id in self._providers:
            raise DuplicateMemoryProviderError(f"memory provider already registered: {memory_id!r}")
        self._providers[memory_id] = provider

    def unregister(self, memory_id: str) -> None:
        self._providers.pop(memory_id, None)

    def get(self, memory_id: str) -> MemoryProvider:
        try:
            return self._providers[memory_id]
        except KeyError:
            raise MemoryProviderNotFoundError(f"no memory provider registered for id: {memory_id!r}") from None

    def list_memory_ids(self) -> tuple[str, ...]:
        """All currently registered memory provider ids, in registration order."""
        return tuple(self._providers.keys())

    def __contains__(self, memory_id: str) -> bool:
        return memory_id in self._providers

    def __len__(self) -> int:
        return len(self._providers)
