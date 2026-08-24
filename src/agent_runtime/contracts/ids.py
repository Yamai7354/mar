"""ID types and generation helpers shared by every runtime contract.

Kept deliberately trivial: IDs are plain strings so contracts serialize
cleanly across process/language boundaries (JSON, HTTP, message queues)
without requiring consumers to depend on this package's types. The
``New*Id`` aliases exist purely for readability in signatures.
"""

from __future__ import annotations

import uuid

# Plain str aliases (not typing.NewType) so contracts stay trivially
# JSON-serializable and interoperable with any consumer, per AR-001's
# "no vendor / no framework" requirement.
RunId = str
AgentId = str
SessionId = str
EventId = str
ErrorId = str


def new_run_id() -> str:
    """Generate a new, unique run identifier."""
    return f"run_{uuid.uuid4().hex}"


def new_event_id() -> str:
    """Generate a new, unique event identifier."""
    return f"evt_{uuid.uuid4().hex}"


def new_error_id() -> str:
    """Generate a new, unique error identifier."""
    return f"err_{uuid.uuid4().hex}"
