"""Tests for ToolRegistry (AR-006)."""

from __future__ import annotations

import pytest

from agent_runtime.tools import DuplicateToolError, Tool, ToolNotFoundError, ToolRegistry


async def _handler(arguments, context):
    return None


def _tool(name: str = "clock") -> Tool:
    return Tool(name=name, handler=_handler)


def test_register_and_get():
    registry = ToolRegistry()
    tool = _tool()
    registry.register(tool)
    assert registry.get("clock") is tool


def test_get_missing_raises():
    registry = ToolRegistry()
    with pytest.raises(ToolNotFoundError):
        registry.get("missing")


def test_register_duplicate_raises():
    registry = ToolRegistry()
    registry.register(_tool())
    with pytest.raises(DuplicateToolError):
        registry.register(_tool())


def test_register_duplicate_with_replace_true_succeeds():
    registry = ToolRegistry()
    registry.register(_tool())
    replacement = _tool()
    registry.register(replacement, replace=True)
    assert registry.get("clock") is replacement


def test_unregister():
    registry = ToolRegistry()
    registry.register(_tool())
    registry.unregister("clock")
    assert "clock" not in registry
    # unregistering something absent is a no-op, not an error
    registry.unregister("clock")


def test_contains_and_len():
    registry = ToolRegistry()
    assert len(registry) == 0
    registry.register(_tool("a"))
    registry.register(_tool("b"))
    assert len(registry) == 2
    assert "a" in registry
    assert "z" not in registry


def test_list_tools():
    registry = ToolRegistry()
    registry.register(_tool("a"))
    registry.register(_tool("b"))
    names = {tool.name for tool in registry.list_tools()}
    assert names == {"a", "b"}
