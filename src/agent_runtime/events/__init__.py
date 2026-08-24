"""AR-004: Runtime event bus.

Provides ``EventType`` — the standard catalog of event type names emitted
throughout the runtime (``RunStarted``, ``ModelRequested``,
``ToolCompleted``, ...) — and ``EventBus``, a multi-subscriber fan-out
publisher satisfying the kernel's ``EventPublisher`` protocol (AR-002).
Subscribers (diagnostics, UI streaming, audit logging, KGK ingestion,
metrics, ...) observe the same event stream independently; the bus never
knows or cares what a subscriber does with an event (project rule 13:
runtime events are not memories — turning one into a memory candidate is a
subscriber's decision, routed through a memory policy, never automatic).
"""

from agent_runtime.events.bus import EventBus, EventHandler, SubscriberErrorHandler, Subscription
from agent_runtime.events.types import EventType

__all__ = [
    "EventBus",
    "EventHandler",
    "EventType",
    "SubscriberErrorHandler",
    "Subscription",
]
