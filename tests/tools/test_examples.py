"""Tests for the clock example tool (AR-006)."""

from __future__ import annotations

import asyncio
from datetime import datetime

from agent_runtime.tools import ToolBus, ToolCall, ToolRegistry, ToolResultStatus
from agent_runtime.tools.examples import make_clock_tool
from tool_doubles import make_context


def test_clock_tool_not_exported_at_top_level():
    import agent_runtime.tools as tools_pkg

    assert not hasattr(tools_pkg, "make_clock_tool")


def test_clock_tool_returns_iso_timestamp_via_bus():
    registry = ToolRegistry()
    registry.register(make_clock_tool())
    bus = ToolBus(registry=registry)
    call = ToolCall(tool_name="clock", arguments={})

    result = asyncio.run(bus.invoke(call, context=make_context()))

    assert result.status is ToolResultStatus.SUCCEEDED
    # raises if not a valid ISO-8601 timestamp
    datetime.fromisoformat(result.output)
