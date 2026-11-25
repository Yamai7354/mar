"""Loopback endpoint validation for OpenAI-compatible local servers."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit


def local_endpoint(url: str, *, allowed_endpoints: tuple[str, ...] = ()) -> str:
    """Validate and normalize a local endpoint URL.

    Enforces loopback (localhost / 127.0.0.1 / ::1) unless explicitly permitted
    via ``allowed_endpoints``. Rejects non-HTTP schemes and credentials in the URL.
    """
    parsed = urlsplit(url)
    hostname = parsed.hostname or ""
    try:
        loopback = hostname == "localhost" or ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        loopback = False

    if (
        (not loopback and url.rstrip("/") not in allowed_endpoints)
        or parsed.scheme != "http"
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Use a loopback or explicitly approved model endpoint without credentials")

    return url.rstrip("/")
