"""agent_runtime.state — the State Provider Abstraction (AR-011).

Separates two kinds of state that must never be conflated (project rule
19): ``RuntimeState`` (step/retries/tool and model call counts/
cancellation — entirely runtime-owned, ephemeral, threaded through
``RunContext`` the same way AR-002's ``cancellation_token`` is) and
``StateProvider`` (application/domain state — "character mood",
"relationship trust", anything else — supplied entirely by project-specific
implementations, with the runtime carrying zero vocabulary for what's
stored behind it).
"""

from __future__ import annotations

from agent_runtime.state.provider import StateProvider
from agent_runtime.state.providers import InMemoryStateProvider
from agent_runtime.state.runtime_state import RuntimeState, get_runtime_state, with_runtime_state

__all__ = [
    "InMemoryStateProvider",
    "RuntimeState",
    "StateProvider",
    "get_runtime_state",
    "with_runtime_state",
]
