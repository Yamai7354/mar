"""Tests for PolicyEngine (AR-007)."""

from __future__ import annotations

import asyncio

import pytest

from agent_runtime.kernel import PolicyGate
from agent_runtime.policy import AllowAllPolicy, CapabilitySet, DenyAllPolicy, PolicyEngine, PolicyNotFoundError, PolicyRegistry, RequireCapabilityPolicy
from policy_doubles import CountingPolicy, make_context


def test_engine_satisfies_kernel_policy_gate_protocol():
    engine = PolicyEngine(registry=PolicyRegistry())
    assert isinstance(engine, PolicyGate)


def test_evaluate_with_no_registered_policies_allows():
    engine = PolicyEngine(registry=PolicyRegistry())
    decision = asyncio.run(engine.evaluate(action="do-thing", context=make_context()))
    assert decision.allowed
    assert decision.policy_id == "policy-engine-empty"


def test_evaluate_runs_every_registered_policy_and_allows():
    registry = PolicyRegistry()
    registry.register("a", AllowAllPolicy())
    registry.register("b", AllowAllPolicy())
    engine = PolicyEngine(registry=registry)

    decision = asyncio.run(engine.evaluate(action="do-thing", context=make_context()))

    assert decision.allowed
    assert decision.metadata["evaluated_policies"] == ["a", "b"]


def test_evaluate_denies_when_any_registered_policy_denies():
    registry = PolicyRegistry()
    registry.register("allow", AllowAllPolicy())
    registry.register("deny", DenyAllPolicy(reason="blocked"))
    engine = PolicyEngine(registry=registry)

    decision = asyncio.run(engine.evaluate(action="do-thing", context=make_context()))

    assert not decision.allowed
    assert decision.reason == "blocked"


def test_evaluate_short_circuits_on_first_denial():
    counting = CountingPolicy()
    registry = PolicyRegistry()
    registry.register("deny", DenyAllPolicy())
    registry.register("counting", counting)
    engine = PolicyEngine(registry=registry)

    asyncio.run(engine.evaluate(action="do-thing", context=make_context()))

    assert counting.calls == 0


def test_evaluate_evaluates_policies_before_a_later_denial():
    counting = CountingPolicy()
    registry = PolicyRegistry()
    registry.register("counting", counting)
    registry.register("deny", DenyAllPolicy())
    engine = PolicyEngine(registry=registry)

    decision = asyncio.run(engine.evaluate(action="do-thing", context=make_context()))

    assert counting.calls == 1
    assert not decision.allowed


def test_evaluate_named_checks_only_the_given_subset():
    registry = PolicyRegistry()
    registry.register("allow", AllowAllPolicy())
    registry.register("deny", DenyAllPolicy())
    engine = PolicyEngine(registry=registry)

    decision = asyncio.run(
        engine.evaluate_named(["allow"], action="do-thing", context=make_context())
    )

    assert decision.allowed


def test_evaluate_named_unknown_policy_name_raises():
    engine = PolicyEngine(registry=PolicyRegistry())
    with pytest.raises(PolicyNotFoundError):
        asyncio.run(engine.evaluate_named(["missing"], action="do-thing", context=make_context()))


def test_capabilities_are_read_from_context_granted_capabilities():
    registry = PolicyRegistry()
    registry.register("require", RequireCapabilityPolicy("dangerous"))
    engine = PolicyEngine(registry=registry)

    denied = asyncio.run(engine.evaluate(action="do-thing", context=make_context()))
    assert not denied.allowed

    context_with_capability = make_context(granted_capabilities=CapabilitySet.of("dangerous"))
    allowed = asyncio.run(engine.evaluate(action="do-thing", context=context_with_capability))
    assert allowed.allowed


def test_missing_granted_capabilities_attribute_defaults_to_empty_set():
    registry = PolicyRegistry()
    registry.register("require", RequireCapabilityPolicy("dangerous"))
    engine = PolicyEngine(registry=registry)

    # make_context() with no granted_capabilities never sets the attribute at all
    decision = asyncio.run(engine.evaluate(action="do-thing", context=make_context()))
    assert not decision.allowed
