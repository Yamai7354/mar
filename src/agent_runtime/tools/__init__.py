"""agent_runtime.tools — the Tool Protocol and Tool Bus (AR-006).

Defines what a tool *is* (``Tool``), how tool calls and their outcomes are
represented (``ToolCall``, ``ToolResult``, ``ToolResultStatus``), where tools
are looked up (``ToolRegistry``), and the single path every tool invocation
goes through (``ToolBus`` — project rule 8: all tool execution goes through
the Tool Bus). Matches ``AgentDefinition.tools`` (AR-003) and feeds
``AgentRegistry``'s ``known_tools`` catalog.
"""

from __future__ import annotations

from agent_runtime.tools.bus import ToolBus
from agent_runtime.tools.contracts import ToolCall, ToolResult, ToolResultStatus
from agent_runtime.tools.registry import DuplicateToolError, ToolNotFoundError, ToolRegistry
from agent_runtime.tools.tool import InvalidToolError, Tool, ToolHandler

__all__ = [
    "DuplicateToolError",
    "InvalidToolError",
    "Tool",
    "ToolBus",
    "ToolCall",
    "ToolHandler",
    "ToolNotFoundError",
    "ToolRegistry",
    "ToolResult",
    "ToolResultStatus",
]
