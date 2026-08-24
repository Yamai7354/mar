"""``MemoryGateway`` — wraps a ``MemoryProvider`` with observability (AR-009).

Reuses the kernel's ``EventPublisher`` protocol and AR-004's ``EventType``
(``MEMORY_RETRIEVED``/``MEMORY_PROPOSED``/``MEMORY_COMMITTED``) rather than
inventing new observability — the same "reuse the kernel's seams" pattern
AR-006/007/008 already established.

``propose`` and ``commit`` are deliberately two separate methods, not one:
``propose`` only publishes a ``MemoryProposed`` event and returns the
candidate unchanged — it never touches the underlying ``MemoryProvider``, so
nothing is actually stored. Only ``commit`` calls
``MemoryProvider.commit``. This mirrors project rule 13 ("runtime events are
not automatically memories") concretely: publishing a proposal is cheap,
observable, and reversible; nothing becomes a stored memory unless something
*else* later makes the separate, deliberate decision to call ``commit`` —
this gateway never does that on a caller's behalf.
"""

from __future__ import annotations

from agent_runtime.contracts import RunContext, RuntimeEvent
from agent_runtime.events import EventType
from agent_runtime.kernel import EventPublisher, NullEventPublisher
from agent_runtime.memory.candidate import MemoryCandidate
from agent_runtime.memory.event import MemoryEvent, MemoryEventKind
from agent_runtime.memory.provider import MemoryProvider
from agent_runtime.memory.query import MemoryQuery
from agent_runtime.memory.result import MemoryResult


class MemoryGateway:
    """The observed entry point to a single ``MemoryProvider``."""

    def __init__(self, *, provider: MemoryProvider, event_publisher: EventPublisher | None = None) -> None:
        self._provider = provider
        self._event_publisher: EventPublisher = event_publisher or NullEventPublisher()

    async def retrieve(self, query: MemoryQuery, *, context: RunContext) -> tuple[MemoryResult, ...]:
        results = tuple(await self._provider.retrieve(query, context=context))
        self._publish(
            EventType.MEMORY_RETRIEVED.value,
            context,
            MemoryEvent(kind=MemoryEventKind.RETRIEVED, query=query, results=results),
        )
        return results

    async def propose(self, candidate: MemoryCandidate, *, context: RunContext) -> MemoryCandidate:
        """Flag ``candidate`` as a memory proposal without storing anything.

        Purely observational: publishes ``MemoryProposed`` and returns the
        candidate unchanged. Whether (and when) it's later actually stored
        is an entirely separate, explicit decision — call ``commit``.
        """
        self._publish(
            EventType.MEMORY_PROPOSED.value, context, MemoryEvent(kind=MemoryEventKind.PROPOSED, candidate=candidate)
        )
        return candidate

    async def commit(self, candidate: MemoryCandidate, *, context: RunContext) -> MemoryResult:
        result = await self._provider.commit(candidate, context=context)
        self._publish(
            EventType.MEMORY_COMMITTED.value,
            context,
            MemoryEvent(kind=MemoryEventKind.COMMITTED, candidate=candidate, results=(result,)),
        )
        return result

    def _publish(self, event_type: str, context: RunContext, memory_event: MemoryEvent) -> None:
        self._event_publisher.publish(
            RuntimeEvent(
                run_id=context.run_id,
                parent_run_id=context.parent_run_id,
                source="memory_gateway",
                event_type=event_type,
                payload=memory_event.model_dump(mode="json"),
            )
        )
