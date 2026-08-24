"""The one agent this quickstart configures.

Calls the tool through the Tool Bus, then feeds the result to the model
provider, and -- if a memory gateway was supplied -- commits the
interaction as a memory. Composed entirely from ``agent_runtime`` seams;
nothing here is a new runtime mechanism.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext, RunError
from agent_runtime.kernel import ExecutionOutcome
from agent_runtime.memory import MemoryCandidate, MemoryGateway
from agent_runtime.models import ModelMessage, ModelProvider, ModelRequest
from agent_runtime.tools import ToolBus, ToolCall


class QuickstartAgentExecutor:
    """Reverses the input via the configured tool, upper-cases the result
    via the configured model, and optionally remembers the interaction."""

    def __init__(self, *, tool_bus: ToolBus, model: ModelProvider, memory: MemoryGateway | None = None) -> None:
        self._tool_bus = tool_bus
        self._model = model
        self._memory = memory

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        text = str(context.request.input or "")

        tool_result = await self._tool_bus.invoke(
            ToolCall(tool_name="reverse_text", arguments={"text": text}, run_id=context.run_id), context=context
        )
        if not tool_result.status.is_success:
            error = tool_result.error or RunError(
                category="tool_failed", message="reverse_text tool call failed", source="quickstart_agent"
            )
            return ExecutionOutcome.fail([error])

        response = await self._model.generate(
            ModelRequest(messages=[ModelMessage(role="user", content=tool_result.output)])
        )

        if self._memory is not None:
            await self._memory.commit(
                MemoryCandidate(content={"input": text, "output": response.content}, source="quickstart_agent"),
                context=context,
            )

        return ExecutionOutcome.ok(output=response.content, usage=response.usage)
