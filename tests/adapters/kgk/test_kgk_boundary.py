"""Boundary spot-check for the KGK adapter — the inverse of every other
subpackage's boundary test.

Everywhere else, "kgk" is a forbidden import token. Here, it's the one
place that's *allowed* to reference it — but only inside the guarded,
lazy ``connect_via_kgk_package`` factory, never at module level. This test
proves both halves: the module imports and works with kgk absent (which is
the actual, unforced condition of this sandbox — kgk truly isn't
installed), and no file in this subpackage has an unconditional
module-level ``import kgk``/``from kgk`` statement. Other vendor/app-specific
tokens stay forbidden here exactly like every other subpackage. The full
automated architectural boundary suite is AR-020's job.
"""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime.adapters.kgk as kgk_adapter_package

FORBIDDEN_IMPORT_TOKENS = (
    # NOTE: "kgk" is deliberately absent from this list — see module docstring.
    "neo4j",
    "fastapi",
    "openai",
    "anthropic",
    "ollama",
    "llama_cpp",
    "vllm",
    "transformers",
    "mina",
    "jade",
)

_MODULE_LEVEL_IMPORT = re.compile(r"^(?:import|from)\s+([\w.]+)", re.MULTILINE)
_ANY_IMPORT = re.compile(r"^\s*(?:import|from)\s+([\w.]+)", re.MULTILINE)


def test_kgk_adapter_package_imports_successfully_without_kgk_installed():
    # If this test file could even be collected and this import already
    # succeeded at module load time above, the assertion here is just
    # documentation of that fact — but assert explicitly anyway.
    assert hasattr(kgk_adapter_package, "KGKMemoryAdapter")
    assert hasattr(kgk_adapter_package, "connect_via_kgk_package")


def test_kgk_is_never_imported_at_module_level():
    kgk_dir = Path(kgk_adapter_package.__file__).parent
    files = sorted(kgk_dir.glob("*.py"))
    assert files, "expected adapters/kgk/*.py source files to exist"

    offenders: list[str] = []
    for path in files:
        text = path.read_text()
        for match in _MODULE_LEVEL_IMPORT.finditer(text):
            module = match.group(1).lower()
            if module == "kgk" or module.startswith("kgk."):
                offenders.append(f"{path.name}: unconditional module-level import of {match.group(1)!r}")

    assert not offenders, f"kgk must only be imported lazily inside a guarded function: {offenders}"


def test_kgk_adapter_source_imports_nothing_else_vendor_or_app_specific():
    kgk_dir = Path(kgk_adapter_package.__file__).parent
    files = sorted(kgk_dir.glob("*.py"))

    offenders: list[str] = []
    for path in files:
        text = path.read_text()
        for match in _ANY_IMPORT.finditer(text):
            module = match.group(1).lower()
            if any(token in module for token in FORBIDDEN_IMPORT_TOKENS):
                offenders.append(f"{path.name}: import of {match.group(1)!r}")

    assert not offenders, f"kgk adapter must not import other vendor/app-specific packages: {offenders}"
