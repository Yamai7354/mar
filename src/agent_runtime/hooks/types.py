"""``HookPoint`` — the standard vocabulary of lifecycle hook points (AR-012).

Mirrors ``EventType`` (AR-004)/``ContextKind`` (AR-008): a canonical,
recommended set of point names — a ``Hook`` isn't restricted to reacting
only to these (an application-specific dispatch call can use any point
name it likes), but every point this runtime's own building blocks
dispatch at comes from here.
"""

from __future__ import annotations

from enum import Enum


class HookPoint(str, Enum):
    """The runtime's standard lifecycle hook points, per the ticket's own list."""

    BEFORE_RUN = "before_run"
    AFTER_RUN = "after_run"
    BEFORE_MODEL = "before_model"
    AFTER_MODEL = "after_model"
    BEFORE_TOOL = "before_tool"
    AFTER_TOOL = "after_tool"
    BEFORE_MEMORY_COMMIT = "before_memory_commit"
    AFTER_MEMORY_COMMIT = "after_memory_commit"
    ON_ERROR = "on_error"
