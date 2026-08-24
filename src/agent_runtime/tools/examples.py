"""A tiny, dependency-free example ``Tool`` (AR-006).

Not exported from ``agent_runtime.tools`` — this exists to give tests, demos,
and later reference agents (AR-017) a real, working tool without pulling in
any external dependency, the same role ``FakeModelProvider`` plays for
``ModelProvider`` (AR-005).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from agent_runtime.contracts import RunContext
from agent_runtime.tools.tool import Tool


async def _clock_handler(arguments: dict[str, Any], context: RunContext) -> str:
    return datetime.now(timezone.utc).isoformat()


def make_clock_tool() -> Tool:
    """Build a no-argument tool that returns the current UTC time."""
    return Tool(
        name="clock",
        handler=_clock_handler,
        description="Returns the current UTC time as an ISO-8601 string.",
        parameters_schema={},
    )
