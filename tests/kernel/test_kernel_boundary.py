"""Spot-check for AR-002's "kernel has no application-specific knowledge"
acceptance criterion.

The full automated architectural boundary suite is AR-020's job; this is a
narrow, cheap check scoped to what AR-002 delivers: no import statement in
kernel/*.py may reference a vendor SDK, KGK, or a specific application, and
no kernel source hard-codes a branch on a literal agent_id (the explicitly
forbidden `if agent_id == "mina":` pattern from the project rules).
"""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime.kernel as kernel_package

FORBIDDEN_IMPORT_TOKENS = (
    "kgk",
    "neo4j",
    "fastapi",
    "openai",
    "ollama",
    "llama_cpp",
    "vllm",
    "mina",
    "jade",
)

_IMPORT_LINE = re.compile(r"^\s*(?:import|from)\s+([\w.]+)", re.MULTILINE)
_AGENT_ID_LITERAL_BRANCH = re.compile(r"agent_id\s*==\s*[\"']")


def _kernel_source_files() -> list[Path]:
    kernel_dir = Path(kernel_package.__file__).parent
    files = sorted(kernel_dir.glob("*.py"))
    assert files, "expected kernel/*.py source files to exist"
    return files


def test_kernel_source_imports_nothing_vendor_or_app_specific():
    offenders: list[str] = []
    for path in _kernel_source_files():
        text = path.read_text()
        for match in _IMPORT_LINE.finditer(text):
            module = match.group(1).lower()
            if any(token in module for token in FORBIDDEN_IMPORT_TOKENS):
                offenders.append(f"{path.name}: import of {match.group(1)!r}")

    assert not offenders, f"kernel modules must not import vendor/app-specific packages: {offenders}"


def test_kernel_source_never_branches_on_a_literal_agent_id():
    offenders = [path.name for path in _kernel_source_files() if _AGENT_ID_LITERAL_BRANCH.search(path.read_text())]
    assert not offenders, f"kernel must not hard-code agent_id branches (rule 5): {offenders}"
