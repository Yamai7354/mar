"""Tests for PolicyRegistry (AR-007)."""

from __future__ import annotations

import pytest

from agent_runtime.policy import AllowAllPolicy, DuplicatePolicyError, PolicyNotFoundError, PolicyRegistry


def test_register_and_get():
    registry = PolicyRegistry()
    policy = AllowAllPolicy()
    registry.register("allow", policy)
    assert registry.get("allow") is policy


def test_get_missing_raises():
    registry = PolicyRegistry()
    with pytest.raises(PolicyNotFoundError):
        registry.get("missing")


def test_register_duplicate_raises():
    registry = PolicyRegistry()
    registry.register("allow", AllowAllPolicy())
    with pytest.raises(DuplicatePolicyError):
        registry.register("allow", AllowAllPolicy())


def test_register_duplicate_with_replace_true_succeeds():
    registry = PolicyRegistry()
    registry.register("allow", AllowAllPolicy())
    replacement = AllowAllPolicy()
    registry.register("allow", replacement, replace=True)
    assert registry.get("allow") is replacement


def test_unregister():
    registry = PolicyRegistry()
    registry.register("allow", AllowAllPolicy())
    registry.unregister("allow")
    assert "allow" not in registry
    registry.unregister("allow")  # no-op


def test_contains_and_len():
    registry = PolicyRegistry()
    assert len(registry) == 0
    registry.register("a", AllowAllPolicy())
    registry.register("b", AllowAllPolicy())
    assert len(registry) == 2
    assert "a" in registry
    assert "z" not in registry


def test_list_names_and_list_policies_preserve_registration_order():
    registry = PolicyRegistry()
    registry.register("first", AllowAllPolicy())
    registry.register("second", AllowAllPolicy())
    assert registry.list_names() == ("first", "second")
    assert len(registry.list_policies()) == 2
