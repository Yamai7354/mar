"""``Tool`` — a registrable, invocable capability (AR-006).

Like ``AgentDefinition`` (AR-003) and unlike the Pydantic contracts in
``contracts.py``, ``Tool`` carries a live callable (``handler``) rather than
pure data, so it is a frozen dataclass, not a Pydantic model — the same
"composition object holding live Python objects" pattern used throughout
this runtime.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from agent_runtime.contracts import RunContext

ToolHandler = Callable[[dict[str, Any], RunContext], Awaitable[Any]]
"""A tool's implementation: given validated arguments and the current
``RunContext``, return the tool's output (any JSON-serializable value, or
an object the calling application understands)."""


class InvalidToolError(ValueError):
    """Raised when a ``Tool`` is constructed with an invalid definition."""


@dataclass(frozen=True)
class Tool:
    """A single invocable tool, registrable in a ``ToolRegistry`` and
    invoked through a ``ToolBus`` — never called directly by an agent.

    ``parameters_schema`` is the minimal JSON-Schema subset understood by
    ``validation.validate_arguments``. ``required_capability`` is optional:
    a tool with no declared capability requirement is invokable by anyone
    who can reach the bus (AR-007 will layer richer capability semantics on
    top of this simple string check).
    """

    name: str
    handler: ToolHandler
    description: str = ""
    parameters_schema: dict[str, Any] = field(default_factory=dict)
    required_capability: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name:
            raise InvalidToolError("Tool.name must be a non-empty string")
        if not callable(self.handler):
            raise InvalidToolError(f"Tool {self.name!r} handler must be callable")
