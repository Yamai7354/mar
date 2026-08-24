"""The one tool this quickstart configures -- a plain ``agent_runtime.tools.Tool``.

Registered in a ``ToolRegistry`` and only ever called through a
``ToolBus`` (project rule 8) -- the executor in ``agent.py`` never calls
this handler directly.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext
from agent_runtime.tools import Tool


async def _reverse_text_handler(arguments: dict[str, Any], context: RunContext) -> str:
    text = str(arguments.get("text", ""))
    return text[::-1]


def make_reverse_text_tool() -> Tool:
    """Build a one-argument tool that reverses whatever text it's given."""
    return Tool(
        name="reverse_text",
        handler=_reverse_text_handler,
        description="Reverses the given text.",
        parameters_schema={"required": ["text"], "properties": {"text": {"type": "string"}}},
    )
