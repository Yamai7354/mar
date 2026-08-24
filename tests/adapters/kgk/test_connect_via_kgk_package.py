"""Tests for connect_via_kgk_package (AR-010).

kgk genuinely is not installed in this environment, so this exercises the
real ImportError path rather than a simulated one.
"""

from __future__ import annotations

import pytest

from agent_runtime.adapters.kgk import KGKNotInstalledError, connect_via_kgk_package


def test_connect_via_kgk_package_raises_when_kgk_is_not_installed():
    with pytest.raises(KGKNotInstalledError):
        connect_via_kgk_package()


def test_kgk_not_installed_error_is_an_import_error():
    assert issubclass(KGKNotInstalledError, ImportError)
