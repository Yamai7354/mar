"""Tests for HookRegistry (AR-012)."""

from __future__ import annotations

import pytest

from agent_runtime.hooks import DuplicateHookError, HookNotFoundError, HookRegistry
from hook_doubles import CountingHook


def test_register_and_get():
    registry = HookRegistry()
    hook = CountingHook()
    registry.register("counter", hook)
    assert registry.get("counter") is hook


def test_get_missing_raises():
    registry = HookRegistry()
    with pytest.raises(HookNotFoundError):
        registry.get("missing")


def test_register_duplicate_raises():
    registry = HookRegistry()
    registry.register("counter", CountingHook())
    with pytest.raises(DuplicateHookError):
        registry.register("counter", CountingHook())


def test_register_duplicate_with_replace_true_succeeds():
    registry = HookRegistry()
    registry.register("counter", CountingHook())
    replacement = CountingHook()
    registry.register("counter", replacement, replace=True)
    assert registry.get("counter") is replacement


def test_unregister():
    registry = HookRegistry()
    registry.register("counter", CountingHook())
    registry.unregister("counter")
    assert "counter" not in registry
    registry.unregister("counter")  # no-op


def test_contains_and_len():
    registry = HookRegistry()
    assert len(registry) == 0
    registry.register("a", CountingHook())
    registry.register("b", CountingHook())
    assert len(registry) == 2
    assert "a" in registry
    assert "z" not in registry


def test_list_names_and_list_hooks_preserve_registration_order():
    registry = HookRegistry()
    registry.register("first", CountingHook())
    registry.register("second", CountingHook())
    assert registry.list_names() == ("first", "second")
    assert len(registry.list_hooks()) == 2
