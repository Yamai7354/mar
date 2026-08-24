"""Tests for the built-in Policy implementations (AR-007)."""

from __future__ import annotations

import asyncio

from agent_runtime.policy import AllowAllPolicy, CapabilitySet, DenyAllPolicy, RequireCapabilityPolicy
from policy_doubles import make_context


def test_allow_all_policy_allows():
    policy = AllowAllPolicy()
    decision = asyncio.run(
        policy.evaluate(action="do-thing", context=make_context(), capabilities=CapabilitySet())
    )
    assert decision.allowed


def test_deny_all_policy_denies():
    policy = DenyAllPolicy(reason="nope")
    decision = asyncio.run(
        policy.evaluate(action="do-thing", context=make_context(), capabilities=CapabilitySet())
    )
    assert not decision.allowed
    assert decision.reason == "nope"


def test_require_capability_policy_denies_without_capability():
    policy = RequireCapabilityPolicy("dangerous")
    decision = asyncio.run(
        policy.evaluate(action="do-thing", context=make_context(), capabilities=CapabilitySet())
    )
    assert not decision.allowed
    assert "dangerous" in decision.reason


def test_require_capability_policy_allows_with_capability():
    policy = RequireCapabilityPolicy("dangerous")
    decision = asyncio.run(
        policy.evaluate(
            action="do-thing", context=make_context(), capabilities=CapabilitySet.of("dangerous")
        )
    )
    assert decision.allowed


def test_require_capability_policy_ignores_unrelated_capabilities():
    policy = RequireCapabilityPolicy("dangerous")
    decision = asyncio.run(
        policy.evaluate(
            action="do-thing", context=make_context(), capabilities=CapabilitySet.of("harmless")
        )
    )
    assert not decision.allowed
