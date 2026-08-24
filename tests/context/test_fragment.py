"""Tests for ContextFragment / ContextKind (AR-008)."""

from __future__ import annotations

import pytest

from agent_runtime.context import ContextFragment, ContextKind


def test_fragment_holds_its_fields():
    fragment = ContextFragment(source="system-prompt", kind=ContextKind.SYSTEM.value, content="be helpful", priority=5)
    assert fragment.source == "system-prompt"
    assert fragment.kind == "system"
    assert fragment.content == "be helpful"
    assert fragment.priority == 5
    assert fragment.metadata == {}


def test_fragment_defaults():
    fragment = ContextFragment(source="a", kind="custom")
    assert fragment.content is None
    assert fragment.priority == 0


def test_fragment_kind_is_not_restricted_to_context_kind_enum():
    # kind stays a plain str: an application-defined kind must work too.
    fragment = ContextFragment(source="a", kind="my-app-specific-kind")
    assert fragment.kind == "my-app-specific-kind"


def test_fragment_is_frozen():
    fragment = ContextFragment(source="a", kind="system")
    with pytest.raises(Exception):
        fragment.content = "changed"  # type: ignore[misc]


def test_context_kind_values():
    assert ContextKind.SYSTEM == "system"
    assert ContextKind.IDENTITY == "identity"
    assert ContextKind.CONVERSATION == "conversation"
    assert ContextKind.MEMORY == "memory"
    assert ContextKind.DOMAIN_STATE == "domain_state"
    assert ContextKind.TOOLS == "tools"
