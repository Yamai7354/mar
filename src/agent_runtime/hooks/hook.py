"""``Hook`` — a single, dynamically-registered lifecycle extension (AR-012).

As small as ``ModelProvider``/``Policy``/``ContextProvider``/``MemoryProvider``
(project rule 16): one async callable, invoked with which ``HookPoint``
fired plus the run's context and a free-form payload. A hook that only
cares about ``before_tool`` simply ignores every other ``point`` it's
called with — one ``Hook`` implementation can react to as many or as few
points as it needs, matching ``AgentDefinition.hooks``'s single flat list
of hook names (AR-003) rather than a separate list per lifecycle point.

Deliberately async (unlike ``EventBus``'s synchronous ``EventHandler``,
AR-004): a hook runs inline, as part of live execution — an
``AgentExecutor`` calling ``HookDispatcher.dispatch`` genuinely awaits each
hook before moving on, rather than fire-and-forget notification the way
published events are.
"""

from __future__ import annotations

from typing import Any, Callable, Protocol, runtime_checkable

from agent_runtime.contracts import RunContext
from agent_runtime.hooks.types import HookPoint


@runtime_checkable
class Hook(Protocol):
    """Reacts to lifecycle points. No built-in identity — keyed externally,
    like ``ModelProvider``, by a ``HookRegistry``."""

    async def __call__(self, *, point: HookPoint, context: RunContext, payload: dict[str, Any]) -> None: ...


HookErrorHandler = Callable[[Exception, HookPoint, str], None]
"""Reports a hook's exception: ``(exc, point, hook_name)``. Mirrors AR-004's
``SubscriberErrorHandler`` shape."""
