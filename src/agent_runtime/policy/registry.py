"""``PolicyRegistry`` — holds named ``Policy`` implementations (AR-007).

Mirrors ``ToolRegistry`` (AR-006), ``ModelRegistry`` (AR-005), and
``AgentRegistry`` (AR-003): a plain in-memory catalog with
register/unregister/get/list. Matches ``AgentDefinition.policies`` (AR-003)
and feeds ``AgentRegistry``'s ``known_policies`` catalog.
"""

from __future__ import annotations

from agent_runtime.policy.policy import Policy


class PolicyNotFoundError(LookupError):
    """Raised when a policy name is not registered."""


class DuplicatePolicyError(ValueError):
    """Raised when registering a policy name that is already registered
    (unless ``replace=True``)."""


class PolicyRegistry:
    """An in-memory catalog of ``Policy`` implementations, keyed by name."""

    def __init__(self) -> None:
        self._policies: dict[str, Policy] = {}

    def register(self, name: str, policy: Policy, *, replace: bool = False) -> None:
        if not replace and name in self._policies:
            raise DuplicatePolicyError(f"policy already registered: {name!r}")
        self._policies[name] = policy

    def unregister(self, name: str) -> None:
        self._policies.pop(name, None)

    def get(self, name: str) -> Policy:
        try:
            return self._policies[name]
        except KeyError:
            raise PolicyNotFoundError(f"no policy registered for name: {name!r}") from None

    def list_names(self) -> tuple[str, ...]:
        """Registered policy names, in registration order."""
        return tuple(self._policies.keys())

    def list_policies(self) -> tuple[Policy, ...]:
        return tuple(self._policies.values())

    def __contains__(self, name: str) -> bool:
        return name in self._policies

    def __len__(self) -> int:
        return len(self._policies)
