"""agent_runtime.context — the Context Provider Pipeline (AR-008).

``ContextFragment`` is the pure-data unit of assembled context (system
context, identity, conversation, memory, domain state, tools, ...);
``ContextProvider`` is the small protocol that contributes fragments;
``ContextProviderRegistry`` holds them by name, matching
``AgentDefinition.context_providers`` (AR-003); ``ContextPipeline`` calls a
given, ordered sequence of named providers and merges their output into one
priority-sorted sequence — modular, reorderable, and independently testable,
per the ticket's own framing.
"""

from __future__ import annotations

from agent_runtime.context.fragment import ContextFragment
from agent_runtime.context.kind import ContextKind
from agent_runtime.context.pipeline import ContextPipeline
from agent_runtime.context.provider import ContextProvider
from agent_runtime.context.providers import RequestInputContextProvider, StaticContextProvider
from agent_runtime.context.registry import (
    ContextProviderNotFoundError,
    ContextProviderRegistry,
    DuplicateContextProviderError,
)

__all__ = [
    "ContextFragment",
    "ContextKind",
    "ContextPipeline",
    "ContextProvider",
    "ContextProviderNotFoundError",
    "ContextProviderRegistry",
    "DuplicateContextProviderError",
    "RequestInputContextProvider",
    "StaticContextProvider",
]
