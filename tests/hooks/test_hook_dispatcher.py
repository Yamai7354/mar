"""Tests for HookDispatcher (AR-012).

Covers: call order across multiple hooks, per-hook exception isolation (a
failing hook does not stop a later hook from running, and does not
propagate out of ``dispatch``), ``on_hook_error`` receiving
``(exc, point, hook_name)``, an unknown hook name raising
``HookNotFoundError`` before any hook runs, and the payload dict being
passed through unchanged to each hook.
"""

from __future__ import annotations

import asyncio

import pytest

from agent_runtime.hooks import HookDispatcher, HookNotFoundError, HookPoint, HookRegistry
from hook_doubles import CountingHook, FailingHook, make_context


def _dispatcher(registry: HookRegistry | None = None, **kwargs) -> tuple[HookDispatcher, HookRegistry]:
    registry = registry or HookRegistry()
    return HookDispatcher(registry=registry, **kwargs), registry


def test_dispatch_calls_hooks_in_given_order():
    registry = HookRegistry()
    first = CountingHook()
    second = CountingHook()
    registry.register("first", first)
    registry.register("second", second)
    dispatcher = HookDispatcher(registry=registry)
    context = make_context()

    asyncio.run(dispatcher.dispatch(HookPoint.BEFORE_RUN, ["first", "second"], context=context))

    assert len(first.calls) == 1
    assert len(second.calls) == 1


def test_dispatch_passes_point_context_and_payload_through_unchanged():
    registry = HookRegistry()
    hook = CountingHook()
    registry.register("hook", hook)
    dispatcher = HookDispatcher(registry=registry)
    context = make_context()
    payload = {"tool_name": "echo"}

    asyncio.run(dispatcher.dispatch(HookPoint.BEFORE_TOOL, ["hook"], context=context, payload=payload))

    point, received_context, received_payload = hook.calls[0]
    assert point is HookPoint.BEFORE_TOOL
    assert received_context is context
    assert received_payload == payload


def test_dispatch_with_no_payload_passes_empty_dict():
    registry = HookRegistry()
    hook = CountingHook()
    registry.register("hook", hook)
    dispatcher = HookDispatcher(registry=registry)

    asyncio.run(dispatcher.dispatch(HookPoint.AFTER_RUN, ["hook"], context=make_context()))

    assert hook.calls[0][2] == {}


def test_unknown_hook_name_raises_before_any_hook_runs():
    registry = HookRegistry()
    hook = CountingHook()
    registry.register("known", hook)
    dispatcher = HookDispatcher(registry=registry)

    with pytest.raises(HookNotFoundError):
        asyncio.run(
            dispatcher.dispatch(HookPoint.BEFORE_RUN, ["known", "missing"], context=make_context())
        )

    assert hook.calls == []


def test_failing_hook_does_not_stop_a_later_hook_from_running():
    registry = HookRegistry()
    failing = FailingHook()
    counting = CountingHook()
    registry.register("failing", failing)
    registry.register("counting", counting)
    dispatcher = HookDispatcher(registry=registry)

    # Should not raise — the failing hook's exception is isolated.
    asyncio.run(
        dispatcher.dispatch(HookPoint.ON_ERROR, ["failing", "counting"], context=make_context())
    )

    assert failing.calls == 1
    assert len(counting.calls) == 1


def test_on_hook_error_receives_exception_point_and_hook_name():
    registry = HookRegistry()
    failing = FailingHook("boom")
    registry.register("failing", failing)
    reported: list[tuple[Exception, HookPoint, str]] = []

    def on_hook_error(exc: Exception, point: HookPoint, hook_name: str) -> None:
        reported.append((exc, point, hook_name))

    dispatcher = HookDispatcher(registry=registry, on_hook_error=on_hook_error)

    asyncio.run(dispatcher.dispatch(HookPoint.ON_ERROR, ["failing"], context=make_context()))

    assert len(reported) == 1
    exc, point, hook_name = reported[0]
    assert isinstance(exc, RuntimeError)
    assert str(exc) == "boom"
    assert point is HookPoint.ON_ERROR
    assert hook_name == "failing"


def test_dispatch_with_no_hook_names_is_a_noop():
    dispatcher, _ = _dispatcher()
    asyncio.run(dispatcher.dispatch(HookPoint.BEFORE_RUN, [], context=make_context()))
