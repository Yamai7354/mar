"""Loopback endpoint validation for OpenAI-compatible local servers."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit


_TAILSCALE_NETWORK = ipaddress.ip_network("100.64.0.0/10")


def local_endpoint(url: str, *, allowed_endpoints: tuple[str, ...] = ()) -> str:
    """Validate and normalize a local endpoint URL.

    Enforces loopback (localhost / 127.0.0.1 / ::1), private, or tailscale networks
    unless explicitly permitted via ``allowed_endpoints``. Rejects non-HTTP schemes
    and credentials in the URL.
    """
    parsed = urlsplit(url)
    hostname = parsed.hostname or ""
    try:
        ip = ipaddress.ip_address(hostname)
        is_local = ip.is_loopback or ip.is_private or ip in _TAILSCALE_NETWORK
    except ValueError:
        is_local = hostname == "localhost"

    if (
        (not is_local and url.rstrip("/") not in allowed_endpoints)
        or parsed.scheme != "http"
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Use a loopback, local/private/tailscale, or explicitly approved model endpoint without credentials")

    return url.rstrip("/")
