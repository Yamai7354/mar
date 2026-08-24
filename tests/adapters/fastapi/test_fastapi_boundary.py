"""Boundary spot-check for the FastAPI adapter — the inverse of every other
subpackage's boundary test, mirroring ``tests/adapters/kgk/test_kgk_boundary.py``.

Everywhere else, "fastapi" is a forbidden import token (every existing
per-subpackage boundary test already lists it in its own
``FORBIDDEN_IMPORT_TOKENS``). Here, it's the one place that's *allowed* --
and unlike kgk's lazy-per-call guard, this adapter imports it at module
level on purpose (router.py's docstring explains why: the whole point of
this subpackage is building real routes, so there's no meaningful
"construct the adapter without fastapi" story the way there is for a
single memory-gateway call). This test proves: the package imports
successfully with fastapi genuinely installed, fastapi IS referenced at
module level here (confirming the deliberate difference from kgk's
pattern, not an oversight), every other forbidden vendor/app-specific
token stays forbidden even inside this subpackage, and -- as a belt-and-
suspenders aggregate check beyond what each individual subpackage's own
boundary test already proves -- no *other* subpackage's source imports
fastapi either. The full automated architectural boundary suite is
AR-020's job.
"""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime.adapters.fastapi as fastapi_adapter_package

FORBIDDEN_IMPORT_TOKENS = (
    # NOTE: "fastapi" is deliberately absent from this list -- see module docstring.
    "kgk",
    "neo4j",
    "openai",
    "anthropic",
    "ollama",
    "llama_cpp",
    "vllm",
    "transformers",
    "mina",
    "jade",
)

_ANY_IMPORT = re.compile(r"^\s*(?:import|from)\s+([\w.]+)", re.MULTILINE)
# Unlike kgk's bare, unguarded module-level import, fastapi's is inside a
# top-level (not function-nested) try/except -- still executed at import
# time, just indented -- so this positive-existence check allows leading
# whitespace rather than requiring column 0.
_MODULE_LEVEL_IMPORT = _ANY_IMPORT


def _fastapi_adapter_dir() -> Path:
    return Path(fastapi_adapter_package.__file__).parent


def test_fastapi_adapter_package_imports_successfully():
    assert hasattr(fastapi_adapter_package, "create_runtime_router")
    assert hasattr(fastapi_adapter_package, "FastAPINotInstalledError")


def test_fastapi_is_imported_at_module_level_here_by_design():
    fastapi_dir = _fastapi_adapter_dir()
    files = sorted(fastapi_dir.glob("*.py"))
    assert files, "expected adapters/fastapi/*.py source files to exist"

    found = False
    for path in files:
        text = path.read_text()
        for match in _MODULE_LEVEL_IMPORT.finditer(text):
            module = match.group(1).lower()
            if module == "fastapi" or module.startswith("fastapi."):
                found = True

    assert found, (
        "adapters/fastapi/ should import fastapi at module level (unlike kgk's "
        "lazy-per-call pattern) -- see router.py's docstring for why"
    )


def test_fastapi_adapter_source_imports_nothing_else_vendor_or_app_specific():
    fastapi_dir = _fastapi_adapter_dir()
    files = sorted(fastapi_dir.glob("*.py"))

    offenders: list[str] = []
    for path in files:
        text = path.read_text()
        for match in _ANY_IMPORT.finditer(text):
            module = match.group(1).lower()
            if any(token in module for token in FORBIDDEN_IMPORT_TOKENS):
                offenders.append(f"{path.name}: import of {match.group(1)!r}")

    assert not offenders, f"fastapi adapter must not import other vendor/app-specific packages: {offenders}"


def test_no_other_subpackage_imports_fastapi():
    src_root = _fastapi_adapter_dir().parent.parent  # .../src/agent_runtime
    assert src_root.name == "agent_runtime"

    offenders: list[str] = []
    for path in sorted(src_root.rglob("*.py")):
        if _fastapi_adapter_dir() in path.parents:
            continue  # this subpackage is the one deliberate exception
        text = path.read_text()
        for match in _ANY_IMPORT.finditer(text):
            module = match.group(1).lower()
            if module == "fastapi" or module.startswith("fastapi."):
                offenders.append(f"{path.relative_to(src_root)}: import of {match.group(1)!r}")

    assert not offenders, f"only adapters/fastapi/ may import fastapi: {offenders}"
