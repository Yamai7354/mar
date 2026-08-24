"""Tests for Capability / CapabilitySet (AR-007)."""

from __future__ import annotations

import pytest

from agent_runtime.policy import Capability, CapabilitySet


def test_capability_holds_its_fields():
    capability = Capability(name="tool:dangerous", description="run dangerous tools")
    assert capability.name == "tool:dangerous"
    assert capability.description == "run dangerous tools"
    assert capability.metadata == {}


def test_capability_requires_non_empty_name():
    with pytest.raises(Exception):
        Capability(name="")


def test_capability_is_frozen():
    capability = Capability(name="a")
    with pytest.raises(Exception):
        capability.name = "b"  # type: ignore[misc]


def test_capability_set_default_is_empty():
    capabilities = CapabilitySet()
    assert len(capabilities) == 0
    assert not capabilities.has("anything")
    assert "anything" not in capabilities


def test_capability_set_of_builds_from_names():
    capabilities = CapabilitySet.of("a", "b")
    assert capabilities.has("a")
    assert "b" in capabilities
    assert not capabilities.has("c")
    assert len(capabilities) == 2


def test_capability_set_from_capabilities():
    capabilities = CapabilitySet.from_capabilities([Capability(name="a"), Capability(name="b")])
    assert capabilities.granted == frozenset({"a", "b"})


def test_capability_set_union():
    left = CapabilitySet.of("a")
    right = CapabilitySet.of("b")
    merged = left.union(right)
    assert merged.granted == frozenset({"a", "b"})
    # originals unaffected
    assert left.granted == frozenset({"a"})


def test_capability_set_granted_interoperates_with_tool_bus_signature():
    # ToolBus.invoke(granted_capabilities: frozenset[str]) — CapabilitySet.granted
    # must be usable directly as that argument with no conversion.
    capabilities = CapabilitySet.of("dangerous")
    assert isinstance(capabilities.granted, frozenset)
    assert "dangerous" in capabilities.granted


def test_capability_set_is_frozen():
    capabilities = CapabilitySet.of("a")
    with pytest.raises(Exception):
        capabilities.granted = frozenset()  # type: ignore[misc]
