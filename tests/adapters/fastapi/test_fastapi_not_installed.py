"""Proves the "runtime can execute without FastAPI installed where optional
dependency separation permits" acceptance criterion for real, even though
fastapi genuinely *is* installed in this project's own venv (it's needed to
exercise the router at all -- see fastapi_doubles.py and
test_fastapi_router.py).

Since we can't literally uninstall fastapi for one test, this simulates its
absence with a ``sys.meta_path`` finder that raises ``ModuleNotFoundError``
for any ``fastapi`` import, then reloads both this adapter (expecting a
clean ``FastAPINotInstalledError``, not a bare ``ModuleNotFoundError``) and
a handful of core subpackages (expecting them to import completely
normally, proving fastapi's absence never reaches the kernel).
"""

from __future__ import annotations

import importlib
import sys

import pytest

# Imported at module level, before any test blocks fastapi, so this is a
# stable class reference held by *this* test module regardless of how many
# times the adapter package gets evicted from sys.modules and reimported
# under the fixture below -- a `from agent_runtime.adapters.fastapi.errors
# import FastAPINotInstalledError` done *inside* a blocked test would
# re-trigger the whole `agent_runtime.adapters.fastapi` package's __init__
# (which itself imports router, which raises) before ever reaching a
# `pytest.raises(...)` block, so the exception would escape uncaught rather
# than being asserted on.
from agent_runtime.adapters.fastapi.errors import FastAPINotInstalledError

_BLOCKED_ROOTS = ("fastapi",)


class _BlockFastAPIFinder:
    """A meta-path finder that makes ``import fastapi`` (and submodules)
    behave as if the package were never installed, without touching the
    real one on disk."""

    def find_module(self, fullname, path=None):  # pragma: no cover - legacy hook, Python still probes it
        if fullname in _BLOCKED_ROOTS or any(fullname.startswith(root + ".") for root in _BLOCKED_ROOTS):
            raise ModuleNotFoundError(f"No module named {fullname!r} (blocked for test)")
        return None

    def find_spec(self, fullname, path, target=None):
        if fullname in _BLOCKED_ROOTS or any(fullname.startswith(root + ".") for root in _BLOCKED_ROOTS):
            raise ModuleNotFoundError(f"No module named {fullname!r} (blocked for test)")
        return None


@pytest.fixture
def fastapi_blocked():
    """Simulates fastapi being uninstalled for the duration of one test:
    evicts every already-imported fastapi* and agent_runtime.adapters.fastapi*
    module from ``sys.modules`` (except ``.errors``, deliberately left
    cached -- see the module docstring: re-evicting it would let the
    re-triggered package ``__init__`` mint a *second*, distinct
    ``FastAPINotInstalledError`` class, which a ``pytest.raises`` against
    the module-level import above would then fail to match) and installs a
    finder that refuses to let the rest be imported again, then restores
    everything on the way out."""
    saved_modules = {
        name: module
        for name, module in sys.modules.items()
        if (
            name == "fastapi"
            or name.startswith("fastapi.")
            or name == "agent_runtime.adapters.fastapi"
            or name.startswith("agent_runtime.adapters.fastapi.")
        )
        and name != "agent_runtime.adapters.fastapi.errors"
    }
    for name in saved_modules:
        del sys.modules[name]

    finder = _BlockFastAPIFinder()
    sys.meta_path.insert(0, finder)
    try:
        yield
    finally:
        sys.meta_path.remove(finder)
        sys.modules.update(saved_modules)


def test_fastapi_import_is_genuinely_blocked_by_the_fixture(fastapi_blocked):
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("fastapi")


def test_importing_the_fastapi_adapter_raises_a_clean_error_not_installed(fastapi_blocked):
    with pytest.raises(FastAPINotInstalledError):
        importlib.import_module("agent_runtime.adapters.fastapi.router")


def test_core_kernel_still_imports_fine_with_fastapi_blocked(fastapi_blocked):
    module = importlib.import_module("agent_runtime.kernel")
    assert hasattr(module, "AgentRuntime")


def test_core_contracts_and_diagnostics_still_import_fine_with_fastapi_blocked(fastapi_blocked):
    contracts = importlib.import_module("agent_runtime.contracts")
    diagnostics = importlib.import_module("agent_runtime.diagnostics")
    assert hasattr(contracts, "RunRequest")
    assert hasattr(diagnostics, "build_run_trace")


def test_a_real_run_executes_end_to_end_with_fastapi_blocked(fastapi_blocked):
    import asyncio

    kernel = importlib.import_module("agent_runtime.kernel")
    contracts = importlib.import_module("agent_runtime.contracts")

    class _EchoExecutor:
        async def execute(self, context):
            return kernel.ExecutionOutcome.ok(output=context.request.input)

    class _Resolver:
        async def resolve(self, agent_id):
            return kernel.ResolvedAgent(agent_id=agent_id, executor=_EchoExecutor())

    runtime = kernel.AgentRuntime(agent_resolver=_Resolver())
    request = contracts.RunRequest(agent_id="echo-agent", input={"ok": True})
    result = asyncio.run(runtime.run(request))
    assert result.status == contracts.RunStatus.SUCCEEDED
    assert result.output == {"ok": True}
