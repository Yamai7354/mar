"""``render_text`` — a human-readable tree rendering of a RunTrace (AR-015).

A convenience on top of the structured ``RunTrace``, in the spirit of the
ticket's own example rendering — not itself an acceptance criterion, and
deliberately not trying to reproduce domain-specific labels ("Planner",
"Validation") the runtime has no vocabulary for (project rule: no
domain-specific concepts in the runtime). What it *can* honestly show is
what the runtime actually knows: component spans (with durations), policy
decisions, and nested child runs.
"""

from __future__ import annotations

from agent_runtime.diagnostics.trace import RunTrace


def render_text(trace: RunTrace, *, _indent: str = "") -> str:
    """Render ``trace`` (and its nested children) as an indented text tree."""
    lines = [f"{_indent}RUN {trace.run_id} ({trace.status})"]
    child_indent = _indent + "    "

    for span in sorted(trace.spans, key=lambda s: s.started_at):
        if span.component == "run":
            continue  # the header line above already represents the run's own span
        duration = f"{span.duration_seconds * 1000:.1f}ms" if span.duration_seconds is not None else "incomplete"
        label = span.metadata.get("tool_name") or span.metadata.get("provider_names") or ""
        suffix = f": {label}" if label else ""
        lines.append(f"{child_indent}├── {span.component}{suffix} ({duration})")

    for decision in trace.policy_decisions:
        verdict = "allow" if decision.allowed else "deny"
        stage = f"[{decision.stage}] " if decision.stage else ""
        lines.append(f"{child_indent}├── policy {stage}{decision.action} -> {verdict} ({decision.policy_id})")

    for child in trace.children:
        lines.append(render_text(child, _indent=child_indent))

    return "\n".join(lines)
