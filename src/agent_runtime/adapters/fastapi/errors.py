"""``FastAPINotInstalledError`` — raised when this adapter is imported without FastAPI installed."""

from __future__ import annotations


class FastAPINotInstalledError(ImportError):
    """Raised by ``agent_runtime.adapters.fastapi`` when the optional ``fastapi``
    dependency is not installed. Install it via ``pip install agent-runtime[fastapi]``."""
