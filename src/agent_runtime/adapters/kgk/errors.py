"""Errors for the KGK memory adapter (AR-010)."""

from __future__ import annotations


class KGKNotInstalledError(ImportError):
    """Raised by ``connect_via_kgk_package`` when the ``kgk`` package isn't installed.

    A subclass of ``ImportError`` rather than a plain runtime error, so it
    behaves like any other "optional dependency missing" failure a caller
    might already know how to catch.
    """
