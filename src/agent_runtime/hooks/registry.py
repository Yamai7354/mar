"""``HookRegistry`` — holds named ``Hook``s (AR-012).

Mirrors ``ToolRegistry``/``PolicyRegistry``/``ContextProviderRegistry``
(the tuple-of-names registries, not ``ModelRegistry``'s single-id shape):
``AgentDefinition.hooks`` (AR-003) is a tuple of names, so an agent can use
any number of hooks at once. Matches ``AgentRegistry``'s
``known_hooks`` catalog.
"""

from __future__ import annotations

from agent_runtime.hooks.hook import Hook


class HookNotFoundError(LookupError):
    """Raised when a hook name is not registered."""


class DuplicateHookError(ValueError):
    """Raised when registering a hook name that is already registered
    (unless ``replace=True``)."""


class HookRegistry:
    """An in-memory catalog of ``Hook``s, keyed by name."""

    def __init__(self) -> None:
        self._hooks: dict[str, Hook] = {}

    def register(self, name: str, hook: Hook, *, replace: bool = False) -> None:
        if not replace and name in self._hooks:
            raise DuplicateHookError(f"hook already registered: {name!r}")
        self._hooks[name] = hook

    def unregister(self, name: str) -> None:
        self._hooks.pop(name, None)

    def get(self, name: str) -> Hook:
        try:
            return self._hooks[name]
        except KeyError:
            raise HookNotFoundError(f"no hook registered for name: {name!r}") from None

    def list_names(self) -> tuple[str, ...]:
        """Registered hook names, in registration order."""
        return tuple(self._hooks.keys())

    def list_hooks(self) -> tuple[Hook, ...]:
        return tuple(self._hooks.values())

    def __contains__(self, name: str) -> bool:
        return name in self._hooks

    def __len__(self) -> int:
        return len(self._hooks)
