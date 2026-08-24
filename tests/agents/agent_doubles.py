"""Shared test doubles for agents tests. Not a test module itself."""

from __future__ import annotations

from agent_runtime.contracts import RunContext
from agent_runtime.kernel import ExecutionOutcome


class EchoExecutor:
    """A minimal AgentExecutor: succeeds immediately, echoing request input as output."""

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        return ExecutionOutcome.ok(output=context.request.input)


class UppercaseExecutor:
    """A minimal AgentExecutor: uppercases string input (used to tell agents apart in tests)."""

    async def execute(self, context: RunContext) -> ExecutionOutcome:
        text = context.request.input
        return ExecutionOutcome.ok(output=text.upper() if isinstance(text, str) else text)


class NotAnExecutor:
    """Deliberately does *not* implement AgentExecutor (no execute method) for negative tests."""
