"""Memory-id generation."""

from __future__ import annotations

import uuid


def new_memory_id() -> str:
    """Generate a new, unique memory identifier."""
    return f"mem_{uuid.uuid4().hex}"
