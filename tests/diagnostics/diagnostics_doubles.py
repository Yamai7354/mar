"""Shared test doubles for diagnostics tests.

Not a test module itself (no ``test_`` prefix) — imported by the actual test
modules in this directory. Named ``diagnostics_doubles`` (not ``doubles``)
per this repo's established convention: every ``tests/<subpkg>/`` doubles
module needs a unique bare module name, since pytest's default "prepend"
import mode collides same-named modules across directories.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from agent_runtime.contracts import RuntimeEvent
from agent_runtime.events import EventType

_BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)


def event(
    *,
    run_id: str,
    event_type: str,
    parent_run_id: str | None = None,
    seconds: float = 0.0,
    source: str = "test",
    payload: dict | None = None,
) -> RuntimeEvent:
    """Builds a RuntimeEvent at a deterministic timestamp (_BASE_TIME + seconds),
    so span-duration math in tests is exact and reproducible."""
    return RuntimeEvent(
        run_id=run_id,
        parent_run_id=parent_run_id,
        source=source,
        event_type=event_type,
        timestamp=_BASE_TIME + timedelta(seconds=seconds),
        payload=payload or {},
    )


def run_lifecycle_events(
    *, run_id: str, parent_run_id: str | None = None, start: float, end: float, status: str = "succeeded"
) -> list[RuntimeEvent]:
    end_type = {
        "succeeded": EventType.RUN_COMPLETED.value,
        "cancelled": EventType.RUN_CANCELLED.value,
    }.get(status, EventType.RUN_FAILED.value)
    return [
        event(run_id=run_id, parent_run_id=parent_run_id, event_type=EventType.RUN_STARTED.value, seconds=start),
        event(
            run_id=run_id,
            parent_run_id=parent_run_id,
            event_type=end_type,
            seconds=end,
            payload={"status": status},
        ),
    ]
