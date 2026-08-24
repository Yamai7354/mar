"""Integration: CancellationController layered over the kernel's real
per-run cancellation token (AR-013), proving propagation to a derived
"child" controller without any change to the kernel's own AR-002
cancellation mechanism.

AR-014 (Parent and Child Run Execution) doesn't exist yet, so there's no
real child *run* to cancel here — this proves the piece AR-013 owns: given
the kernel's real token for an in-flight run, a ``CancellationController``
wrapping it, and a child derived from that controller, cancelling the run
through the kernel's existing ``AgentRuntime.cancel()`` is observed by the
child controller too.
"""

from __future__ import annotations

import asyncio

from agent_runtime.budget import CancellationController
from agent_runtime.contracts import RunError, RunRequest, RunStatus
from agent_runtime.kernel import AgentRuntime, ExecutionOutcome
from budget_doubles import FakeAgentResolver


class ControllerAwareExecutor:
    """Wraps the kernel's own cancellation_token in a CancellationController,
    derives a child from it, signals ``started``, then waits for the *child*
    controller (not the raw token) to observe cancellation."""

    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.child_saw_cancellation: bool | None = None

    async def execute(self, context) -> ExecutionOutcome:
        parent_controller = CancellationController(token=context.cancellation_token)
        child_controller = parent_controller.child()
        self.started.set()
        await context.cancellation_token.wait()
        self.child_saw_cancellation = child_controller.is_cancelled
        return ExecutionOutcome.fail(
            [RunError(category="cancelled", message="observed via CancellationController", source="fake_agent")],
            status=RunStatus.CANCELLED,
        )


async def test_kernel_cancel_is_observed_by_a_child_cancellation_controller():
    executor = ControllerAwareExecutor()
    runtime = AgentRuntime(agent_resolver=FakeAgentResolver({"long-agent": executor}))
    request = RunRequest(agent_id="long-agent")

    task = asyncio.create_task(runtime.run(request))
    await executor.started.wait()
    assert runtime.cancel(request.run_id) is True

    result = await task

    assert result.status is RunStatus.CANCELLED
    assert executor.child_saw_cancellation is True


def test_a_controller_created_independently_of_any_run_still_propagates():
    parent = CancellationController()
    child = parent.child()
    grandchild = child.child()

    parent.cancel()

    assert child.is_cancelled is True
    assert grandchild.is_cancelled is True
