"""AR-001: Core runtime contracts.

Fully-typed, dependency-free data models used throughout the runtime:
``RunRequest`` (input), ``RunContext`` (live execution context),
``RunResult`` (output), ``RuntimeEvent`` (activity envelope), ``RunStatus``
(lifecycle), ``RunError`` (structured failure), ``UsageRecord`` (resource
consumption), and ``RunMetadata`` (provenance/bookkeeping).

These contracts depend only on Pydantic and the standard library — never on
a specific LLM vendor, KGK, Neo4j, FastAPI, or a specific agent — so they
can be imported independently by any consumer, including code that never
touches the rest of the runtime.
"""

from agent_runtime.contracts.context import RunContext
from agent_runtime.contracts.errors import RunError
from agent_runtime.contracts.events import RuntimeEvent
from agent_runtime.contracts.ids import (
    AgentId,
    ErrorId,
    EventId,
    RunId,
    SessionId,
    new_error_id,
    new_event_id,
    new_run_id,
)
from agent_runtime.contracts.metadata import RunMetadata
from agent_runtime.contracts.request import RunRequest
from agent_runtime.contracts.result import RunResult
from agent_runtime.contracts.status import RunStatus
from agent_runtime.contracts.usage import UsageRecord

__all__ = [
    "AgentId",
    "ErrorId",
    "EventId",
    "RunContext",
    "RunError",
    "RunId",
    "RunMetadata",
    "RunRequest",
    "RunResult",
    "RunStatus",
    "RuntimeEvent",
    "SessionId",
    "UsageRecord",
    "new_error_id",
    "new_event_id",
    "new_run_id",
]
