"""``ToolBus`` — the single path through which every tool is invoked (AR-006).

Project rule 8: all tool execution goes through the Tool Bus. Nothing in
this runtime — an ``AgentExecutor``, a hook, an adapter — calls
``tool.handler`` directly; everything goes through ``ToolBus.invoke``, which
gives every tool call the same validation, capability check, policy
evaluation, cancellation check, budget enforcement, and event trail,
regardless of which tool or which caller.

Reuses the kernel's ``PolicyGate``/``EventPublisher`` protocols and default
implementations (AR-002) rather than inventing tool-specific versions —
those seams are already exactly what's needed here, and AR-007's real
``PolicyEngine`` will satisfy the same ``PolicyGate`` protocol this bus
already depends on.
"""

from __future__ import annotations

from typing import Any

from agent_runtime.contracts import RunContext, RunError, RuntimeEvent, UsageRecord
from agent_runtime.events import EventType
from agent_runtime.kernel import AllowAllPolicyGate, EventPublisher, NullEventPublisher, PolicyGate
from agent_runtime.tools.contracts import ToolCall, ToolResult, ToolResultStatus
from agent_runtime.tools.registry import ToolNotFoundError, ToolRegistry
from agent_runtime.tools.validation import validate_arguments


class ToolBus:
    """Validates, authorizes, and executes ``ToolCall``s against a ``ToolRegistry``.

    ``invoke`` implements one fixed pipeline for every call:

        publish ToolRequested
        -> resolve tool (NOT_FOUND)
        -> validate arguments (INVALID_ARGUMENTS)
        -> check required_capability (UNAUTHORIZED)
        -> evaluate policy (DENIED)
        -> check cancellation (CANCELLED)
        -> check call budget (BUDGET_EXCEEDED)
        -> run handler (FAILED on exception, else SUCCEEDED)
        -> publish ToolCompleted

    Every path — including every rejection — publishes both events and
    returns a ``ToolResult``; the handler itself only ever runs once every
    earlier gate has passed.
    """

    def __init__(
        self,
        *,
        registry: ToolRegistry,
        policy_gate: PolicyGate | None = None,
        event_publisher: EventPublisher | None = None,
        max_calls: int | None = None,
    ) -> None:
        self._registry = registry
        self._policy_gate: PolicyGate = policy_gate or AllowAllPolicyGate()
        self._event_publisher: EventPublisher = event_publisher or NullEventPublisher()
        self._max_calls = max_calls
        self._call_count = 0

    @property
    def call_count(self) -> int:
        return self._call_count

    async def invoke(
        self,
        call: ToolCall,
        *,
        context: RunContext,
        granted_capabilities: frozenset[str] = frozenset(),
    ) -> ToolResult:
        self._publish(EventType.TOOL_REQUESTED.value, context, {"call_id": call.call_id, "tool_name": call.tool_name})

        try:
            tool = self._registry.get(call.tool_name)
        except ToolNotFoundError as exc:
            return self._finish(
                call,
                context,
                status=ToolResultStatus.NOT_FOUND,
                error=RunError(category="tool_not_found", message=str(exc), source="tool_bus"),
            )

        errors = validate_arguments(tool.parameters_schema, call.arguments)
        if errors:
            return self._finish(
                call,
                context,
                status=ToolResultStatus.INVALID_ARGUMENTS,
                error=RunError(
                    category="invalid_arguments",
                    message="; ".join(errors),
                    source="tool_bus",
                    metadata={"errors": errors},
                ),
            )

        if tool.required_capability is not None and tool.required_capability not in granted_capabilities:
            return self._finish(
                call,
                context,
                status=ToolResultStatus.UNAUTHORIZED,
                error=RunError(
                    category="unauthorized",
                    message=(
                        f"tool {tool.name!r} requires capability "
                        f"{tool.required_capability!r}, which was not granted"
                    ),
                    source="tool_bus",
                    metadata={"required_capability": tool.required_capability},
                ),
            )

        decision = await self._policy_gate.evaluate(
            action=f"tool:{tool.name}", context=context, metadata={"call_id": call.call_id}
        )
        if not decision.allowed:
            return self._finish(
                call,
                context,
                status=ToolResultStatus.DENIED,
                error=RunError(
                    category="policy_denied",
                    message=decision.reason,
                    source="tool_bus",
                    metadata={"policy_id": decision.policy_id},
                ),
            )

        cancellation_token = getattr(context, "cancellation_token", None)
        if cancellation_token is not None and cancellation_token.is_set():
            return self._finish(
                call,
                context,
                status=ToolResultStatus.CANCELLED,
                error=RunError(category="cancelled", message="Run was cancelled before tool execution.", source="tool_bus"),
            )

        if self._max_calls is not None and self._call_count >= self._max_calls:
            return self._finish(
                call,
                context,
                status=ToolResultStatus.BUDGET_EXCEEDED,
                error=RunError(
                    category="budget_exceeded",
                    message=f"tool call budget of {self._max_calls} exceeded",
                    source="tool_bus",
                    metadata={"max_calls": self._max_calls},
                ),
            )

        self._call_count += 1
        try:
            output = await tool.handler(call.arguments, context)
        except Exception as exc:  # noqa: BLE001 - a handler's internal failure becomes a RunError, not a crash
            return self._finish(
                call,
                context,
                status=ToolResultStatus.FAILED,
                error=RunError(
                    category="tool_failure", message=str(exc) or exc.__class__.__name__, source="tool_bus", detail=repr(exc)
                ),
            )

        return self._finish(
            call,
            context,
            status=ToolResultStatus.SUCCEEDED,
            output=output,
            usage=UsageRecord(tool_calls=1),
        )

    def _finish(
        self,
        call: ToolCall,
        context: RunContext,
        *,
        status: ToolResultStatus,
        output: Any = None,
        error: RunError | None = None,
        usage: UsageRecord | None = None,
    ) -> ToolResult:
        result = ToolResult(
            call_id=call.call_id,
            tool_name=call.tool_name,
            status=status,
            output=output,
            error=error,
            usage=usage or UsageRecord(),
        )
        self._publish(
            EventType.TOOL_COMPLETED.value,
            context,
            {"call_id": call.call_id, "tool_name": call.tool_name, "status": status.value},
        )
        return result

    def _publish(self, event_type: str, context: RunContext, payload: dict[str, Any]) -> None:
        self._event_publisher.publish(
            RuntimeEvent(
                run_id=context.run_id,
                parent_run_id=context.parent_run_id,
                source="tool_bus",
                event_type=event_type,
                payload=payload,
            )
        )
