"""agent_runtime.policy — the Capability and Policy Engine (AR-007).

``Capability``/``CapabilitySet`` describe what an agent or caller can
theoretically do; ``Policy``/``PolicyEngine`` decide whether a specific
action is actually permitted in the current context — kept as two distinct
concepts throughout (project rule 11), never merged into one. ``PolicyEngine``
satisfies the kernel's ``PolicyGate`` protocol (AR-002) directly, so it drops
straight into ``AgentRuntime(policy_gate=...)`` and ``ToolBus(policy_gate=...)``
(AR-006) with no adapter needed. ``PolicyDecision`` itself is not redefined
here — it's the kernel's own contract (AR-002), reused rather than duplicated,
and re-exported below for convenience.
"""

from __future__ import annotations

from agent_runtime.kernel import PolicyDecision
from agent_runtime.policy.capability import Capability, CapabilitySet
from agent_runtime.policy.engine import PolicyEngine
from agent_runtime.policy.policies import AllowAllPolicy, DenyAllPolicy, RequireCapabilityPolicy
from agent_runtime.policy.policy import Policy
from agent_runtime.policy.registry import DuplicatePolicyError, PolicyNotFoundError, PolicyRegistry

__all__ = [
    "AllowAllPolicy",
    "Capability",
    "CapabilitySet",
    "DenyAllPolicy",
    "DuplicatePolicyError",
    "Policy",
    "PolicyDecision",
    "PolicyEngine",
    "PolicyNotFoundError",
    "PolicyRegistry",
    "RequireCapabilityPolicy",
]
