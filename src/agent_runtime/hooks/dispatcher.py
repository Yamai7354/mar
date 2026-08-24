"""``HookDispatcher`` — invokes named hooks at a lifecycle point (AR-012).

Mirrors ``PolicyEngine.evaluate_named``/``ContextPipeline.assemble``: given an
explicit, caller-supplied list of names (typically ``AgentDefinition.hooks``,
AR-003), resolve each through a ``HookRegistry`` and invoke it in order.

Error handling deliberately follows ``EventBus`` (AR-004), not
``ContextPipeline`` (AR-008): a single hook's exception is isolated — caught,
optionally reported via ``on_hook_error``, and does not stop the remaining
hooks or the run itself. Hooks are extensions of the lifecycle, not part of
its critical path, so one misbehaving hook must not be able to break
execution for every agent that happens to share a hook point. An unknown
hook *name*, by contrast, is not isolated: it is a wiring/config bug (the
name doesn't exist in the registry at all, so there is nothing to even
attempt), and propagates immediately as ``HookNotFoundError`` — the same
choice ``PolicyEngine.evaluate_named`` makes for an unknown policy name.
"""

from __future__ import annotations

from typing import Any, Iterable

from agent_runtime.contracts import RunContext
from agent_runtime.hooks.hook import Hook, HookErrorHandler
from agent_runtime.hooks.registry import HookRegistry
from agent_runtime.hooks.types import HookPoint


class HookDispatcher:
    """Dispatches a lifecycle point to a caller-chosen subset of registered hooks."""

    def __init__(self, *, registry: HookRegistry, on_hook_error: HookErrorHandler | None = None) -> None:
        self._registry = registry
        self._on_hook_error = on_hook_error

    async def dispatch(
        self,
        point: HookPoint,
        hook_names: Iterable[str],
        *,
        context: RunContext,
        payload: dict[str, Any] | None = None,
    ) -> None:
        """Invoke each named hook, in order, for ``point``.

        Each hook name must already be registered (``HookNotFoundError``
        propagates immediately if not — a wiring bug, resolved before any
        hook runs). A hook's own exception, raised during the ``await``, is
        caught and isolated: reported to ``on_hook_error`` if given, then
        dispatch continues with the next hook.
        """
        resolved: list[tuple[str, Hook]] = [(name, self._registry.get(name)) for name in hook_names]
        effective_payload = payload or {}

        for name, hook in resolved:
            try:
                await hook(point=point, context=context, payload=effective_payload)
            except Exception as exc:  # noqa: BLE001 - deliberate per-hook isolation
                if self._on_hook_error is not None:
                    self._on_hook_error(exc, point, name)
