"""``ContextKind`` — the standard vocabulary of context-fragment kinds (AR-008).

Mirrors AR-004's ``EventType``: a canonical, recommended set of kind names —
not a closed list nothing else may ever use. ``ContextFragment.kind`` stays a
plain ``str`` field rather than being typed to this enum, so an
application's own ``ContextProvider`` can contribute a kind this runtime
never anticipated without any change here.
"""

from __future__ import annotations

from enum import Enum


class ContextKind(str, Enum):
    """The runtime's standard context-fragment kinds, per the ticket's own
    examples: system context, identity, conversation, memory, domain state,
    tools."""

    SYSTEM = "system"
    IDENTITY = "identity"
    CONVERSATION = "conversation"
    MEMORY = "memory"
    DOMAIN_STATE = "domain_state"
    TOOLS = "tools"
