"""agent_runtime.adapters.kgk — the KGK memory adapter (AR-010).

Translates between the runtime's generic ``MemoryProvider`` contracts
(AR-009) and KGK's retrieval/ingestion API. This is the *only* subpackage in
the runtime that is even conceptually aware KGK exists; every other module
depends only on ``agent_runtime.memory``'s generic protocol.

``KGKMemoryAdapter`` itself has no import-time dependency on any ``kgk``
package — it's built via dependency injection against the ``KGKClient``
Protocol, which is a deliberately minimal, illustrative placeholder shape
(this runtime doesn't have first-hand knowledge of KGK's actual API; adjust
it at integration time). ``connect_via_kgk_package`` is the one place a real
``import kgk`` is attempted, and only lazily, inside that function.
"""

from __future__ import annotations

from agent_runtime.adapters.kgk.adapter import KGKMemoryAdapter, connect_via_kgk_package
from agent_runtime.adapters.kgk.client import KGKClient
from agent_runtime.adapters.kgk.errors import KGKNotInstalledError

__all__ = [
    "KGKClient",
    "KGKMemoryAdapter",
    "KGKNotInstalledError",
    "connect_via_kgk_package",
]
