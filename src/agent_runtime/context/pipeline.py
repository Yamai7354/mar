"""``ContextPipeline`` — assembles named ``ContextProvider``s into one ordered
fragment sequence (AR-008).

Shaped like AR-007's ``PolicyEngine.evaluate_named``: given an explicit,
caller-supplied sequence of provider names, call each in turn and combine
the results — modular (providers are independent, swappable units),
reorderable (the caller's ``provider_names`` sequence *is* the assembly
order, and ``ContextFragment.priority`` lets fragments be reordered
independently of it), and independently testable (each ``ContextProvider``
can be exercised alone, with no pipeline involved at all).

Reuses the kernel's ``EventPublisher`` protocol and AR-004's ``EventType``
(``CONTEXT_REQUESTED``/``CONTEXT_ASSEMBLED``) rather than inventing new
observability of its own — the same "reuse the kernel's seams" pattern
AR-006 and AR-007 already established. A provider's exception is
deliberately *not* caught here: silently degrading an agent's context on a
provider failure is worse than failing loud, so the exception propagates to
whatever called ``assemble`` (typically an ``AgentExecutor``, whose own
exception the kernel already turns into a RunError — no separate error
handling is needed at this layer, project rule 17).
"""

from __future__ import annotations

from collections.abc import Iterable

from agent_runtime.context.fragment import ContextFragment
from agent_runtime.context.registry import ContextProviderRegistry
from agent_runtime.contracts import RunContext, RuntimeEvent
from agent_runtime.events import EventType
from agent_runtime.kernel import EventPublisher, NullEventPublisher


class ContextPipeline:
    """Assembles context by calling named providers, in order, and merging
    their fragments into one priority-sorted sequence."""

    def __init__(self, *, registry: ContextProviderRegistry, event_publisher: EventPublisher | None = None) -> None:
        self._registry = registry
        self._event_publisher: EventPublisher = event_publisher or NullEventPublisher()

    async def assemble(
        self, provider_names: Iterable[str], *, context: RunContext
    ) -> tuple[ContextFragment, ...]:
        """Call each named provider in order and return the merged fragments.

        The merged sequence is stable-sorted by ``ContextFragment.priority``
        (lower first); fragments with equal priority keep provider-call
        order, so an unset/uniform priority (the default) simply preserves
        ``provider_names`` order.
        """
        names = tuple(provider_names)
        self._publish(EventType.CONTEXT_REQUESTED.value, context, {"provider_names": list(names)})

        fragments: list[ContextFragment] = []
        for name in names:
            provider = self._registry.get(name)
            fragments.extend(await provider.provide(context=context))

        fragments.sort(key=lambda fragment: fragment.priority)

        self._publish(
            EventType.CONTEXT_ASSEMBLED.value,
            context,
            {"provider_names": list(names), "fragment_count": len(fragments)},
        )
        return tuple(fragments)

    def _publish(self, event_type: str, context: RunContext, payload: dict) -> None:
        self._event_publisher.publish(
            RuntimeEvent(
                run_id=context.run_id,
                parent_run_id=context.parent_run_id,
                source="context_pipeline",
                event_type=event_type,
                payload=payload,
            )
        )
