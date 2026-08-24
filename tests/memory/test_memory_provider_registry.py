"""Tests for MemoryProviderRegistry (AR-009)."""

from __future__ import annotations

import pytest

from agent_runtime.memory import DuplicateMemoryProviderError, InMemoryMemoryProvider, MemoryProviderNotFoundError, MemoryProviderRegistry


def test_register_and_get():
    registry = MemoryProviderRegistry()
    provider = InMemoryMemoryProvider()
    registry.register("default", provider)
    assert registry.get("default") is provider


def test_get_missing_raises():
    registry = MemoryProviderRegistry()
    with pytest.raises(MemoryProviderNotFoundError):
        registry.get("missing")


def test_register_empty_id_raises():
    registry = MemoryProviderRegistry()
    with pytest.raises(ValueError):
        registry.register("", InMemoryMemoryProvider())


def test_register_non_conforming_object_raises_type_error():
    registry = MemoryProviderRegistry()
    with pytest.raises(TypeError):
        registry.register("bad", object())  # type: ignore[arg-type]


def test_register_duplicate_raises():
    registry = MemoryProviderRegistry()
    registry.register("default", InMemoryMemoryProvider())
    with pytest.raises(DuplicateMemoryProviderError):
        registry.register("default", InMemoryMemoryProvider())


def test_register_duplicate_with_replace_true_succeeds():
    registry = MemoryProviderRegistry()
    registry.register("default", InMemoryMemoryProvider())
    replacement = InMemoryMemoryProvider()
    registry.register("default", replacement, replace=True)
    assert registry.get("default") is replacement


def test_unregister():
    registry = MemoryProviderRegistry()
    registry.register("default", InMemoryMemoryProvider())
    registry.unregister("default")
    assert "default" not in registry
    registry.unregister("default")  # no-op


def test_contains_len_and_list_memory_ids():
    registry = MemoryProviderRegistry()
    assert len(registry) == 0
    registry.register("a", InMemoryMemoryProvider())
    registry.register("b", InMemoryMemoryProvider())
    assert len(registry) == 2
    assert "a" in registry
    assert registry.list_memory_ids() == ("a", "b")
