"""``ToolRegistry`` — holds ``Tool`` definitions by name (AR-006).

Mirrors ``AgentRegistry`` (AR-003) and ``ModelRegistry`` (AR-005): a plain
in-memory catalog with register/unregister/get/list. No isinstance
validation is needed here the way ``AgentRegistry`` validates
``execution_strategy`` — ``Tool.__post_init__`` already self-validates.
"""

from __future__ import annotations

from agent_runtime.tools.tool import Tool


class ToolNotFoundError(LookupError):
    """Raised when a tool name is not registered."""


class DuplicateToolError(ValueError):
    """Raised when registering a tool name that is already registered
    (unless ``replace=True``)."""


class ToolRegistry:
    """An in-memory catalog of ``Tool`` definitions, keyed by name."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool, *, replace: bool = False) -> None:
        if not replace and tool.name in self._tools:
            raise DuplicateToolError(f"tool already registered: {tool.name!r}")
        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        self._tools.pop(name, None)

    def get(self, name: str) -> Tool:
        try:
            return self._tools[name]
        except KeyError:
            raise ToolNotFoundError(f"no tool registered for name: {name!r}") from None

    def list_tools(self) -> tuple[Tool, ...]:
        return tuple(self._tools.values())

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __len__(self) -> int:
        return len(self._tools)
