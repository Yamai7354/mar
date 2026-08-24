"""AR-015: Event-Backed Diagnostics.

Makes runtime behavior inspectable and explainable, derived primarily from
the ``RuntimeEvent`` stream (AR-001/AR-004) rather than subsystem-specific
logging — every subsystem built since AR-004 (kernel, ``ContextPipeline``,
``MemoryGateway``, ``ToolBus``) already publishes events; this ticket adds
nothing new to emit, only a reconstruction layer on top of what already
exists.

``build_run_trace``/``build_run_traces`` replay a flat ``list[RuntimeEvent]``
(e.g. an ``InMemoryEventPublisher.events``, or a single ``RunResult.events``)
into a ``RunTrace``: this run's own timeline, ``ComponentSpan`` timings
(start/end event pairs like ``ContextRequested``/``ContextAssembled`` or
``ToolRequested``/``ToolCompleted``, matched by ``call_id`` where available),
``PolicyDecisionRecord``s (from ``PolicyEvaluated`` events), and child runs
(AR-014) nested by ``parent_run_id``. ``render_text`` renders a ``RunTrace``
as a readable indented tree.

Two of the ticket's "capture" items — model usage and retries — have no
dedicated event source yet (nothing emits ``ModelRequested``/``ModelResponded``
or a retry-specific event today; ``RunResult.usage`` already carries model
usage as a rollup instead). The span-matching machinery here is defined for
``ModelRequested``/``ModelResponded`` regardless, so a future executor that
starts emitting them is diagnosed for free with no change to this package.
"""

from __future__ import annotations

from agent_runtime.diagnostics.builder import AmbiguousRootRunError, build_run_trace, build_run_traces
from agent_runtime.diagnostics.policy_record import PolicyDecisionRecord
from agent_runtime.diagnostics.render import render_text
from agent_runtime.diagnostics.span import ComponentSpan
from agent_runtime.diagnostics.trace import RunTrace

__all__ = [
    "AmbiguousRootRunError",
    "ComponentSpan",
    "PolicyDecisionRecord",
    "RunTrace",
    "build_run_trace",
    "build_run_traces",
    "render_text",
]
