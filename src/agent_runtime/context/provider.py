"""``ContextProvider`` — contributes fragments toward a run's assembled context (AR-008).

Deliberately as small as ``AgentExecutor``/``ModelProvider``/``Policy``
(project rule 16): given the current ``RunContext``, return the fragments
this provider contributes. A provider carries no identity of its own — like
``ModelProvider`` and ``Policy``, it's keyed by name externally, in a
``ContextProviderRegistry``, matching ``AgentDefinition.context_providers``
(AR-003).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from agent_runtime.context.fragment import ContextFragment
from agent_runtime.contracts import RunContext


@runtime_checkable
class ContextProvider(Protocol):
    """Contributes zero or more ``ContextFragment``s for a run."""

    async def provide(self, *, context: RunContext) -> Sequence[ContextFragment]: ...
