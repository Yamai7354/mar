"""EventBus — standard multi-subscriber event stream for runtime activity (AR-004).

Fans a single ``RuntimeEvent`` out to every interested subscriber without
the publisher (the kernel, or any other emitter) knowing what a subscriber
does with it — diagnostics, UI streaming, audit logging, KGK ingestion, and
metrics can all observe the same stream independently (project rule 13:
runtime events are not memories; a subscriber deciding to turn one into a
memory candidate is *that subscriber's* decision, routed through a memory
policy — the bus itself never writes anywhere).

``EventBus.publish`` satisfies the kernel's ``EventPublisher`` protocol
(``kernel/protocols.py``), so ``AgentRuntime(event_publisher=EventBus())``
works directly.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from uuid import uuid4

from agent_runtime.contracts import RuntimeEvent

EventHandler = Callable[[RuntimeEvent], None]
SubscriberErrorHandler = Callable[[Exception, RuntimeEvent, EventHandler], None]


@dataclass(frozen=True)
class Subscription:
    """A handle to an active subscription. Call ``.cancel()`` to stop receiving events."""

    subscription_id: str
    event_types: frozenset[str] | None
    _bus: EventBus = field(repr=False, compare=False)

    def cancel(self) -> None:
        self._bus._unsubscribe(self.subscription_id)  # noqa: SLF001 - Subscription/EventBus are a matched pair


class EventBus:
    """Fans out published ``RuntimeEvent``s to every matching subscriber.

    Each subscriber is a plain, synchronous callable — matching the
    kernel's ``EventPublisher.publish`` signature. A subscriber that raises
    is isolated: its exception never reaches the publisher (the kernel) or
    other subscribers; it's reported to the optional ``on_subscriber_error``
    hook instead, so one broken diagnostics subscriber can never break a
    run or block delivery to anyone else.
    """

    def __init__(self, *, on_subscriber_error: SubscriberErrorHandler | None = None) -> None:
        self._subscriptions: dict[str, tuple[frozenset[str] | None, EventHandler]] = {}
        self._on_subscriber_error = on_subscriber_error

    def subscribe(self, handler: EventHandler, *, event_types: Iterable[str] | None = None) -> Subscription:
        """Register ``handler`` to receive published events.

        If ``event_types`` is given, only events whose ``event_type`` is in
        that set are delivered to this handler; otherwise every event is.
        """
        subscription_id = uuid4().hex
        types = frozenset(event_types) if event_types is not None else None
        self._subscriptions[subscription_id] = (types, handler)
        return Subscription(subscription_id=subscription_id, event_types=types, _bus=self)

    def publish(self, event: RuntimeEvent) -> None:
        """Deliver ``event`` to every current subscriber whose filter matches it.

        Satisfies the kernel's ``EventPublisher`` protocol (AR-002).
        """
        for types, handler in list(self._subscriptions.values()):
            if types is not None and event.event_type not in types:
                continue
            try:
                handler(event)
            except Exception as exc:  # noqa: BLE001 - one subscriber's failure must never break another's delivery
                if self._on_subscriber_error is not None:
                    self._on_subscriber_error(exc, event, handler)

    def unsubscribe(self, subscription: Subscription) -> None:
        """Stop delivering events to ``subscription``'s handler. Equivalent to ``subscription.cancel()``."""
        self._unsubscribe(subscription.subscription_id)

    def _unsubscribe(self, subscription_id: str) -> None:
        self._subscriptions.pop(subscription_id, None)

    @property
    def subscriber_count(self) -> int:
        return len(self._subscriptions)
