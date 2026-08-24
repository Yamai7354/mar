"""``build_run_traces``/``build_run_trace`` — reconstruct RunTrace(s) from raw events (AR-015).

The whole point of this ticket: nothing here reads from a live kernel,
``ToolBus``, or any other subsystem — every ``RunTrace`` is built purely by
replaying a flat ``list[RuntimeEvent]`` (e.g. an ``InMemoryEventPublisher``'s
``.events``, or a single ``RunResult.events``) after the fact. A run's
lineage, timing, and decisions are already fully recoverable from its event
history alone, by construction — the same events every other subsystem was
already emitting for AR-004 through AR-014, not a new logging concern.
"""

from __future__ import annotations

from collections.abc import Sequence

from agent_runtime.contracts import RuntimeEvent
from agent_runtime.diagnostics.policy_record import PolicyDecisionRecord
from agent_runtime.diagnostics.span import ComponentSpan
from agent_runtime.diagnostics.trace import RunTrace
from agent_runtime.events import EventType

# (component name, start event_type, end event_types, payload key to match start<->end by
# -- None means match in FIFO emission order instead, which is exact whenever a run only
# ever has one of that component in flight at a time; ToolBus's call_id is the one case
# where concurrent instances are plausible, hence the explicit id key there.)
_SPAN_DEFINITIONS: tuple[tuple[str, str, tuple[str, ...], str | None], ...] = (
    (
        "run",
        EventType.RUN_STARTED.value,
        (EventType.RUN_COMPLETED.value, EventType.RUN_FAILED.value, EventType.RUN_CANCELLED.value),
        None,
    ),
    ("context_assembly", EventType.CONTEXT_REQUESTED.value, (EventType.CONTEXT_ASSEMBLED.value,), None),
    ("tool_call", EventType.TOOL_REQUESTED.value, (EventType.TOOL_COMPLETED.value,), "call_id"),
    # Forward-looking: no subsystem emits ModelRequested/ModelResponded yet (AR-005's
    # ModelProvider is a plain protocol with no EventPublisher wired to it), but the pairing
    # is defined now so a future executor that does emit them is diagnosed for free.
    ("model_call", EventType.MODEL_REQUESTED.value, (EventType.MODEL_RESPONDED.value,), None),
)

_TERMINAL_RUN_EVENT_TYPES = {
    EventType.RUN_COMPLETED.value,
    EventType.RUN_FAILED.value,
    EventType.RUN_CANCELLED.value,
}


class AmbiguousRootRunError(ValueError):
    """Raised by ``build_run_trace`` when the given events contain more than
    one run with no parent present in that same event set, and no
    ``root_run_id`` was given to disambiguate."""


def _match_spans(run_events: list[RuntimeEvent]) -> list[ComponentSpan]:
    spans: list[ComponentSpan] = []
    for component, start_type, end_types, id_key in _SPAN_DEFINITIONS:
        pending_by_id: dict[object, RuntimeEvent] = {}
        pending_fifo: list[RuntimeEvent] = []
        for event in run_events:
            if event.event_type == start_type:
                if id_key is not None:
                    pending_by_id[event.payload.get(id_key)] = event
                else:
                    pending_fifo.append(event)
            elif event.event_type in end_types:
                start_event: RuntimeEvent | None
                if id_key is not None:
                    start_event = pending_by_id.pop(event.payload.get(id_key), None)
                else:
                    start_event = pending_fifo.pop(0) if pending_fifo else None
                if start_event is not None:
                    spans.append(
                        ComponentSpan(
                            component=component,
                            run_id=event.run_id,
                            start_event_id=start_event.event_id,
                            end_event_id=event.event_id,
                            started_at=start_event.timestamp,
                            ended_at=event.timestamp,
                            duration_seconds=(event.timestamp - start_event.timestamp).total_seconds(),
                            metadata={**start_event.payload, **event.payload},
                        )
                    )
        leftover = list(pending_by_id.values()) if id_key is not None else pending_fifo
        for start_event in leftover:
            spans.append(
                ComponentSpan(
                    component=component,
                    run_id=start_event.run_id,
                    start_event_id=start_event.event_id,
                    started_at=start_event.timestamp,
                    metadata=dict(start_event.payload),
                )
            )
    return spans


def _extract_policy_decisions(run_events: list[RuntimeEvent]) -> list[PolicyDecisionRecord]:
    records = []
    for event in run_events:
        if event.event_type == EventType.POLICY_EVALUATED.value:
            payload = event.payload
            records.append(
                PolicyDecisionRecord(
                    run_id=event.run_id,
                    stage=payload.get("stage"),
                    action=payload.get("action", ""),
                    allowed=bool(payload.get("allowed", False)),
                    policy_id=payload.get("policy_id", ""),
                    reason=payload.get("reason", ""),
                    occurred_at=event.timestamp,
                )
            )
    return records


def _infer_status(run_events: list[RuntimeEvent]) -> str:
    terminal = next((e for e in reversed(run_events) if e.event_type in _TERMINAL_RUN_EVENT_TYPES), None)
    if terminal is None:
        return "in_progress"
    if "status" in terminal.payload:
        return str(terminal.payload["status"])
    if terminal.event_type == EventType.RUN_CANCELLED.value:
        return "cancelled"
    if terminal.event_type == EventType.RUN_COMPLETED.value:
        return "succeeded"
    return "failed"


def build_run_traces(events: Sequence[RuntimeEvent]) -> dict[str, RunTrace]:
    """Reconstruct every run represented in ``events`` as a ``RunTrace``, keyed by run_id.

    Each returned trace's ``children`` are fully nested (a child run's own
    ``RunTrace`` sits inside its parent's ``children`` list, recursively) —
    this is the primary entry point when ``events`` spans a whole run tree
    (e.g. a shared ``InMemoryEventPublisher.events`` across parent and child
    runs, AR-014); ``build_run_trace`` is a convenience for the common
    single-root case.
    """
    by_run: dict[str, list[RuntimeEvent]] = {}
    parent_of: dict[str, str | None] = {}
    for event in events:
        by_run.setdefault(event.run_id, []).append(event)
        parent_of.setdefault(event.run_id, event.parent_run_id)

    for run_events in by_run.values():
        run_events.sort(key=lambda e: e.timestamp)

    bases: dict[str, RunTrace] = {}
    for run_id, run_events in by_run.items():
        spans = _match_spans(run_events)
        run_span = next((s for s in spans if s.component == "run"), None)
        bases[run_id] = RunTrace(
            run_id=run_id,
            parent_run_id=parent_of[run_id],
            status=_infer_status(run_events),
            started_at=run_events[0].timestamp if run_events else None,
            ended_at=run_span.ended_at if run_span else None,
            duration_seconds=run_span.duration_seconds if run_span else None,
            timeline=run_events,
            spans=spans,
            policy_decisions=_extract_policy_decisions(run_events),
        )

    children_of: dict[str, list[str]] = {}
    for run_id, parent_id in parent_of.items():
        if parent_id is not None and parent_id in bases:
            children_of.setdefault(parent_id, []).append(run_id)

    finalized: dict[str, RunTrace] = {}

    def finalize(run_id: str) -> RunTrace:
        if run_id not in finalized:
            child_traces = [finalize(child_id) for child_id in children_of.get(run_id, [])]
            finalized[run_id] = bases[run_id].model_copy(update={"children": child_traces})
        return finalized[run_id]

    return {run_id: finalize(run_id) for run_id in bases}


def build_run_trace(events: Sequence[RuntimeEvent], *, root_run_id: str | None = None) -> RunTrace:
    """Reconstruct a single ``RunTrace`` (with children nested) from ``events``.

    If ``root_run_id`` is omitted, the root is inferred: the one run in
    ``events`` whose parent (if any) is not itself present in ``events``.
    Raises ``AmbiguousRootRunError`` if more than one such run exists and
    ``root_run_id`` wasn't given to disambiguate, and ``ValueError`` if
    ``events`` is empty or ``root_run_id`` isn't present at all.
    """
    traces = build_run_traces(events)
    if not traces:
        raise ValueError("no events given -- nothing to reconstruct")

    if root_run_id is not None:
        try:
            return traces[root_run_id]
        except KeyError:
            raise ValueError(f"no events found for root_run_id={root_run_id!r}") from None

    roots = [trace for trace in traces.values() if trace.parent_run_id is None or trace.parent_run_id not in traces]
    if len(roots) != 1:
        raise AmbiguousRootRunError(
            f"expected exactly one root run in the given events, found {len(roots)} "
            f"({[r.run_id for r in roots]}); pass root_run_id explicitly."
        )
    return roots[0]
