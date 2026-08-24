"""Tests for Tool (AR-006)."""

from __future__ import annotations

import pytest

from agent_runtime.tools import InvalidToolError, Tool


async def _handler(arguments, context):
    return "ok"


def test_tool_holds_its_fields():
    tool = Tool(name="echo", handler=_handler, description="echoes", parameters_schema={"type": "object"})
    assert tool.name == "echo"
    assert tool.handler is _handler
    assert tool.description == "echoes"
    assert tool.parameters_schema == {"type": "object"}
    assert tool.required_capability is None
    assert tool.metadata == {}


def test_tool_defaults():
    tool = Tool(name="clock", handler=_handler)
    assert tool.parameters_schema == {}
    assert tool.metadata == {}


def test_tool_rejects_empty_name():
    with pytest.raises(InvalidToolError):
        Tool(name="", handler=_handler)


def test_tool_rejects_non_callable_handler():
    with pytest.raises(InvalidToolError):
        Tool(name="broken", handler="not callable")  # type: ignore[arg-type]


def test_tool_is_frozen():
    tool = Tool(name="echo", handler=_handler)
    with pytest.raises(Exception):
        tool.name = "renamed"  # type: ignore[misc]
