"""Tests for ContextProviderRegistry (AR-008)."""

from __future__ import annotations

import pytest

from agent_runtime.context import ContextProviderNotFoundError, ContextProviderRegistry, DuplicateContextProviderError
from context_doubles import CountingProvider


def test_register_and_get():
    registry = ContextProviderRegistry()
    provider = CountingProvider("a")
    registry.register("a", provider)
    assert registry.get("a") is provider


def test_get_missing_raises():
    registry = ContextProviderRegistry()
    with pytest.raises(ContextProviderNotFoundError):
        registry.get("missing")


def test_register_duplicate_raises():
    registry = ContextProviderRegistry()
    registry.register("a", CountingProvider("a"))
    with pytest.raises(DuplicateContextProviderError):
        registry.register("a", CountingProvider("a"))


def test_register_duplicate_with_replace_true_succeeds():
    registry = ContextProviderRegistry()
    registry.register("a", CountingProvider("a"))
    replacement = CountingProvider("a")
    registry.register("a", replacement, replace=True)
    assert registry.get("a") is replacement


def test_unregister():
    registry = ContextProviderRegistry()
    registry.register("a", CountingProvider("a"))
    registry.unregister("a")
    assert "a" not in registry
    registry.unregister("a")  # no-op


def test_contains_and_len():
    registry = ContextProviderRegistry()
    assert len(registry) == 0
    registry.register("a", CountingProvider("a"))
    registry.register("b", CountingProvider("b"))
    assert len(registry) == 2
    assert "a" in registry
    assert "z" not in registry


def test_list_names_and_list_providers_preserve_registration_order():
    registry = ContextProviderRegistry()
    registry.register("first", CountingProvider("first"))
    registry.register("second", CountingProvider("second"))
    assert registry.list_names() == ("first", "second")
    assert len(registry.list_providers()) == 2
