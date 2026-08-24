"""AR-020 — Architectural Boundary Tests: the consolidated, centrally-run
automated guard suite.

Every implemented subpackage since AR-002 has shipped its own narrow
boundary spot-check (``tests/<subpackage>/test_<subpackage>_boundary.py``),
each scanning only its own directory for forbidden vendor/app-specific
imports. Those stay in place — they're cheap, they localize a failure to
one subpackage immediately, and removing them would lose that immediacy.

This module is different: it is the one place that checks the *whole*
``agent_runtime`` source tree at once, against the exact list of failure
conditions AR-020's ticket names, so no future subpackage can slip through
by simply never getting its own local boundary test written. If a new
subpackage is added and nobody remembers to copy the per-subpackage
pattern, this suite still catches a violation because it walks every
``*.py`` file under ``src/agent_runtime`` unconditionally.

**Dependency direction, documented once here (also see README.md's
"Architectural Boundaries" section and each subsystem's own docstring):**

- The kernel (``agent_runtime.kernel``) never imports any concrete
  subsystem implementation — not ``agents``, not ``tools``, not
  ``memory``'s providers, not any adapter. It depends only on the small
  protocols it owns (``AgentResolver``, ``PolicyGate``, ``EventPublisher``)
  (rule 2, rule 15).
- Only two subpackages are allowed to import a named external
  vendor/framework package: ``agent_runtime.adapters.kgk`` (and only
  ``kgk`` itself, lazily, never at module level) and
  ``agent_runtime.adapters.fastapi`` (and only ``fastapi``/its own runtime
  deps). Every other module in ``src/agent_runtime`` — including
  ``adapters.kgk`` and ``adapters.fastapi`` themselves, for tokens that
  aren't *their own* vendor — stays free of vendor SDK, HTTP framework, and
  application-specific (Mina/Jade/any other consuming project) imports
  (rules 1, 3, 18).
- No module outside ``tools.bus`` ever calls a ``Tool``'s ``handler``
  directly (rule 8) — every tool call goes through ``ToolBus.invoke``.
- No module outside ``memory.gateway`` ever calls a ``MemoryProvider``'s
  ``commit`` directly (rule 13's corollary: a write must be observable) —
  every memory write goes through ``MemoryGateway.commit``.
- ``src/agent_runtime`` never imports anything from ``examples/`` — the
  dependency direction between the runtime and any of its illustrative
  consumer proofs (Mina Next, the quickstart) is one-way: consumers import
  the runtime, never the reverse.

**"Boundary rules execute in CI"**: see ``.github/workflows/ci.yml``, which
runs the full ``pytest`` suite (this module included) on every push and
pull request — there is no external CI service reachable from this sandbox
to point at, so the workflow file is the mechanism that demonstrates and
will enforce the intent the moment this repository is pushed to GitHub.

**"Violations fail loudly"**: every assertion below lists every offending
file and the exact matched import/call, not just a boolean pass/fail.
"""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime

# ---------------------------------------------------------------------------
# Source tree discovery
# ---------------------------------------------------------------------------

_RUNTIME_ROOT = Path(agent_runtime.__file__).resolve().parent


def _all_source_files() -> list[Path]:
    files = sorted(p for p in _RUNTIME_ROOT.rglob("*.py") if "__pycache__" not in p.parts)
    assert files, "expected to find source files under src/agent_runtime"
    return files


def _relative(path: Path) -> str:
    return path.relative_to(_RUNTIME_ROOT).as_posix()


def _is_under(path: Path, subpackage: str) -> bool:
    return subpackage in path.relative_to(_RUNTIME_ROOT).parts


_IMPORT_LINE = re.compile(r"^\s*(?:import|from)\s+([\w.]+)", re.MULTILINE)


def _import_offenders(files: list[Path], tokens: tuple[str, ...]) -> list[str]:
    offenders: list[str] = []
    for path in files:
        text = path.read_text()
        for match in _IMPORT_LINE.finditer(text):
            module = match.group(1).lower()
            if any(token in module for token in tokens):
                offenders.append(f"{_relative(path)}: import of {match.group(1)!r}")
    return offenders


# ---------------------------------------------------------------------------
# 1 & 2. "core runtime imports Mina" / "core runtime imports Jade"
# ---------------------------------------------------------------------------

APPLICATION_SPECIFIC_TOKENS = ("mina", "jade", "mina_next", "quickstart_app")


def test_core_runtime_never_imports_mina_or_jade_or_any_named_consuming_project():
    offenders = _import_offenders(_all_source_files(), APPLICATION_SPECIFIC_TOKENS)
    assert not offenders, (
        "agent_runtime must stay project-agnostic (rule 1) -- no module may import "
        f"a named consuming application: {offenders}"
    )


def test_core_runtime_never_imports_anything_from_the_examples_tree():
    # A second, independent proof of the same rule from the opposite
    # direction: no source file's import line references a module living
    # outside the installed package at all in a way that points at
    # examples/ specifically (belt-and-suspenders alongside the token scan
    # above, which only catches *named* projects).
    offenders = [
        _relative(path)
        for path in _all_source_files()
        if re.search(r"^\s*(?:import|from)\s+examples\b", path.read_text(), re.MULTILINE)
    ]
    assert not offenders, f"agent_runtime must never import from examples/: {offenders}"


# ---------------------------------------------------------------------------
# 3. "core runtime imports project-specific state models"
# ---------------------------------------------------------------------------


def test_state_subpackage_defines_no_project_specific_state_shape():
    """``agent_runtime.state`` ships only the generic ``StateProvider``
    protocol + ``InMemoryStateProvider`` (AR-011) -- a project's own state
    shape (Mina's "mood"/"relationship trust", or anything equivalent) must
    never be hard-coded as a class/field here. A source scan can't prove a
    negative about every possible future project, so this test instead
    pins down what IS allowed: the module's own public surface stays fixed
    to the generic names, so an accidental addition of a concrete,
    project-shaped model is caught by an unexpected new export.
    """
    import agent_runtime.state as state_package

    unexpected = set(state_package.__all__) - {
        "StateProvider",
        "RuntimeState",
        "InMemoryStateProvider",
        "get_runtime_state",
        "with_runtime_state",
    }
    assert not unexpected, (
        f"agent_runtime.state grew unexpected exports {unexpected} -- verify none of these "
        "is a project-specific state model (rule 1/14) rather than a generic addition"
    )


# ---------------------------------------------------------------------------
# 4. "runtime directly imports KGK implementation internals outside the KGK adapter"
# ---------------------------------------------------------------------------


def test_kgk_is_never_imported_anywhere_outside_the_kgk_adapter():
    files = [path for path in _all_source_files() if not _is_under(path, "kgk")]
    offenders = _import_offenders(files, ("kgk",))
    assert not offenders, (
        "only agent_runtime.adapters.kgk may reference the kgk package -- everything else must "
        f"depend solely on the generic MemoryProvider protocol (AR-009/AR-010): {offenders}"
    )
    # The adapter's own module-level-import discipline (kgk may only be
    # imported lazily inside the guarded connect_via_kgk_package factory,
    # never unconditionally) is proven in detail by
    # tests/adapters/kgk/test_kgk_boundary.py -- not repeated here.


# ---------------------------------------------------------------------------
# 5. "HTTP frameworks leak into core execution modules"
# ---------------------------------------------------------------------------

HTTP_FRAMEWORK_TOKENS = ("fastapi", "starlette", "uvicorn", "flask", "django", "aiohttp", "quart")


def test_http_frameworks_never_leak_outside_the_fastapi_adapter():
    files = [path for path in _all_source_files() if not _is_under(path, "fastapi")]
    offenders = _import_offenders(files, HTTP_FRAMEWORK_TOKENS)
    assert not offenders, (
        "HTTP frameworks are adapter-only infrastructure (rule 18: FastAPI is an adapter, not "
        f"the runtime) -- found outside agent_runtime.adapters.fastapi: {offenders}"
    )


# ---------------------------------------------------------------------------
# 6. "model-provider SDKs leak into generic runtime modules"
# ---------------------------------------------------------------------------

MODEL_PROVIDER_SDK_TOKENS = (
    "openai",
    "anthropic",
    "cohere",
    "mistralai",
    "groq",
    "ollama",
    "llama_cpp",
    "vllm",
    "transformers",
)


def test_model_provider_sdks_never_leak_into_the_runtime():
    # Unlike kgk/fastapi, no adapter for a concrete model-provider SDK
    # exists yet -- agent_runtime.models ships only the generic
    # ModelProvider/StreamingModelProvider protocols and FakeModelProvider
    # (AR-005). So this check has no directory exception at all: these
    # tokens are forbidden everywhere in the source tree.
    offenders = _import_offenders(_all_source_files(), MODEL_PROVIDER_SDK_TOKENS)
    assert not offenders, (
        "agent_runtime.models must stay provider-agnostic (rule 6: all model access goes "
        f"through the Model Provider abstraction) -- found a vendor SDK import: {offenders}"
    )


# ---------------------------------------------------------------------------
# 7. "tools bypass the Tool Bus"
# ---------------------------------------------------------------------------

_HANDLER_CALL = re.compile(r"\.handler\(")


def test_tool_handlers_are_only_ever_invoked_through_the_tool_bus():
    offenders = []
    for path in _all_source_files():
        for _ in _HANDLER_CALL.finditer(path.read_text()):
            if _relative(path) != "tools/bus.py":
                offenders.append(_relative(path))
    assert not offenders, (
        f"a Tool.handler must only be called from tools/bus.py's ToolBus.invoke (rule 8): {offenders}"
    )


# ---------------------------------------------------------------------------
# 8. "memory writes bypass the Memory Provider interface"
# ---------------------------------------------------------------------------

_PROVIDER_COMMIT_CALL = re.compile(r"\bprovider\.commit\(")
_PROVIDER_RETRIEVE_CALL = re.compile(r"\bprovider\.retrieve\(")


def test_memory_provider_commit_is_only_ever_called_through_the_memory_gateway():
    offenders = []
    for path in _all_source_files():
        if _relative(path) == "memory/gateway.py":
            continue
        if _PROVIDER_COMMIT_CALL.search(path.read_text()):
            offenders.append(_relative(path))
    assert not offenders, (
        "a MemoryProvider.commit must only be called from memory/gateway.py's "
        f"MemoryGateway.commit -- a memory write must always be observable: {offenders}"
    )


def test_memory_provider_retrieve_is_only_ever_called_through_the_memory_gateway():
    # Not required by the ticket's own wording (which names writes
    # specifically), but the same reasoning applies symmetrically and costs
    # nothing extra to check.
    offenders = []
    for path in _all_source_files():
        if _relative(path) == "memory/gateway.py":
            continue
        if _PROVIDER_RETRIEVE_CALL.search(path.read_text()):
            offenders.append(_relative(path))
    assert not offenders, f"a MemoryProvider.retrieve must only be called from memory/gateway.py: {offenders}"


# ---------------------------------------------------------------------------
# Adapter boundaries mechanically enforced (acceptance criterion)
# ---------------------------------------------------------------------------


def test_only_the_two_adapter_subpackages_exist_under_adapters():
    """Pins down the current adapter surface so a new adapter subpackage
    doesn't silently start being treated as vendor-aware by every check
    above without a human deciding it belongs in the exception lists."""
    adapters_dir = _RUNTIME_ROOT / "adapters"
    subpackages = {p.name for p in adapters_dir.iterdir() if p.is_dir() and p.name != "__pycache__"}
    assert subpackages == {"kgk", "fastapi"}, (
        f"unexpected adapter subpackage(s) {subpackages - {'kgk', 'fastapi'}} -- if this is "
        "intentional, add matching exceptions to this module's HTTP/vendor/SDK checks"
    )
