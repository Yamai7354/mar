from agent_runtime.contracts import RuntimeEvent
from agent_runtime.events import EventBus, EventType
from agent_runtime.kernel import EventPublisher


def _event(event_type: str = "RunStarted", *, run_id: str = "run_1", parent_run_id: str | None = None) -> RuntimeEvent:
    return RuntimeEvent(run_id=run_id, parent_run_id=parent_run_id, source="test", event_type=event_type)


def test_event_bus_satisfies_the_kernel_event_publisher_protocol():
    assert isinstance(EventBus(), EventPublisher)


def test_single_subscriber_receives_published_event():
    bus = EventBus()
    received: list[RuntimeEvent] = []
    bus.subscribe(received.append)

    event = _event()
    bus.publish(event)

    assert received == [event]


def test_multiple_subscribers_all_receive_the_same_event():
    bus = EventBus()
    diagnostics: list[RuntimeEvent] = []
    audit: list[RuntimeEvent] = []
    metrics: list[RuntimeEvent] = []
    bus.subscribe(diagnostics.append)
    bus.subscribe(audit.append)
    bus.subscribe(metrics.append)

    event = _event()
    bus.publish(event)

    assert diagnostics == [event]
    assert audit == [event]
    assert metrics == [event]


def test_event_types_filter_only_delivers_matching_events():
    bus = EventBus()
    memory_only: list[RuntimeEvent] = []
    everything: list[RuntimeEvent] = []
    bus.subscribe(memory_only.append, event_types={EventType.MEMORY_PROPOSED, EventType.MEMORY_COMMITTED})
    bus.subscribe(everything.append)

    bus.publish(_event(EventType.RUN_STARTED.value))
    bus.publish(_event(EventType.MEMORY_PROPOSED.value))

    assert [e.event_type for e in memory_only] == ["MemoryProposed"]
    assert [e.event_type for e in everything] == ["RunStarted", "MemoryProposed"]


def test_a_raising_subscriber_does_not_block_delivery_to_others_or_propagate():
    bus = EventBus()
    received: list[RuntimeEvent] = []

    def broken_subscriber(event: RuntimeEvent) -> None:
        raise RuntimeError("diagnostics backend is down")

    bus.subscribe(broken_subscriber)
    bus.subscribe(received.append)

    bus.publish(_event())  # must not raise

    assert len(received) == 1


def test_subscriber_error_hook_is_invoked_with_exception_event_and_handler():
    errors: list[tuple[Exception, RuntimeEvent, object]] = []

    def broken_subscriber(event: RuntimeEvent) -> None:
        raise ValueError("boom")

    bus = EventBus(on_subscriber_error=lambda exc, event, handler: errors.append((exc, event, handler)))
    bus.subscribe(broken_subscriber)

    published = _event()
    bus.publish(published)

    assert len(errors) == 1
    exc, event, handler = errors[0]
    assert isinstance(exc, ValueError)
    assert event is published
    assert handler is broken_subscriber


def test_cancel_stops_future_delivery_but_not_retroactively():
    bus = EventBus()
    received: list[RuntimeEvent] = []
    subscription = bus.subscribe(received.append)

    bus.publish(_event(run_id="run_1"))
    subscription.cancel()
    bus.publish(_event(run_id="run_2"))

    assert [e.run_id for e in received] == ["run_1"]


def test_unsubscribe_via_bus_is_equivalent_to_subscription_cancel():
    bus = EventBus()
    received: list[RuntimeEvent] = []
    subscription = bus.subscribe(received.append)

    bus.unsubscribe(subscription)
    bus.publish(_event())

    assert received == []


def test_subscriber_count_reflects_active_subscriptions():
    bus = EventBus()
    assert bus.subscriber_count == 0

    sub_a = bus.subscribe(lambda event: None)
    bus.subscribe(lambda event: None)
    assert bus.subscriber_count == 2

    sub_a.cancel()
    assert bus.subscriber_count == 1


def test_lineage_is_preserved_through_the_bus():
    bus = EventBus()
    received: list[RuntimeEvent] = []
    bus.subscribe(received.append)

    bus.publish(_event(run_id="run_child", parent_run_id="run_parent"))

    assert received[0].run_id == "run_child"
    assert received[0].parent_run_id == "run_parent"


def test_events_remain_serializable_after_passing_through_the_bus():
    bus = EventBus()
    received: list[RuntimeEvent] = []
    bus.subscribe(received.append)

    bus.publish(_event(EventType.TOOL_COMPLETED.value))

    raw = received[0].model_dump_json()
    assert '"event_type":"ToolCompleted"' in raw.replace(" ", "")
