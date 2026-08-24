"""Call-id generation for tool invocations."""

from __future__ import annotations

import uuid


def new_call_id() -> str:
    """Generate a new, unique tool-call identifier."""
    return f"call_{uuid.uuid4().hex}"
