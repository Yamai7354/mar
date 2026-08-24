"""``ContextProviderRegistry`` — holds named ``ContextProvider``s (AR-008).

Mirrors ``PolicyRegistry`` (AR-007), ``ToolRegistry`` (AR-006), and
``ModelRegistry`` (AR-005): a plain in-memory catalog with
register/unregister/get/list. Matches ``AgentDefinition.context_providers``
(AR-003) and feeds ``AgentRegistry``'s ``known_context_providers`` catalog.
"""

from __future__ import annotations

from agent_runtime.context.provider import ContextProvider


class ContextProviderNotFoundError(LookupError):
    """Raised when a context provider name is not registered."""


class DuplicateContextProviderError(ValueError):
    """Raised when registering a context provider name that is already
    registered (unless ``replace=True``)."""


class ContextProviderRegistry:
    """An in-memory catalog of ``ContextProvider``s, keyed by name."""

    def __init__(self) -> None:
        self._providers: dict[str, ContextProvider] = {}

    def register(self, name: str, provider: ContextProvider, *, replace: bool = False) -> None:
        if not replace and name in self._providers:
            raise DuplicateContextProviderError(f"context provider already registered: {name!r}")
        self._providers[name] = provider

    def unregister(self, name: str) -> None:
        self._providers.pop(name, None)

    def get(self, name: str) -> ContextProvider:
        try:
            return self._providers[name]
        except KeyError:
            raise ContextProviderNotFoundError(f"no context provider registered for name: {name!r}") from None

    def list_names(self) -> tuple[str, ...]:
        """Registered provider names, in registration order."""
        return tuple(self._providers.keys())

    def list_providers(self) -> tuple[ContextProvider, ...]:
        return tuple(self._providers.values())

    def __contains__(self, name: str) -> bool:
        return name in self._providers

    def __len__(self) -> int:
        return len(self._providers)
