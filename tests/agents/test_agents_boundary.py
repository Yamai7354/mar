"""Spot-check for AR-003's constraint: "Do not permit code such as
`if agent == 'mina':` inside the runtime." Mirrors
tests/kernel/test_kernel_boundary.py, scoped to agents/*.py. The full
automated architectural boundary suite is AR-020's job.
"""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime.agents as agents_package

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
_LITERAL_ID_BRANCH = re.compile(r"\b(?:agent_id|id|agent)\s*==\s*[\"']")


def _agents_source_files() -> list[Path]:
    agents_dir = Path(agents_package.__file__).parent
    files = sorted(agents_dir.glob("*.py"))
    assert files, "expected agents/*.py source files to exist"
    return files


def test_agents_source_imports_nothing_vendor_or_app_specific():
    offenders: list[str] = []
    for path in _agents_source_files():
        text = path.read_text()
        for match in _IMPORT_LINE.finditer(text):
            module = match.group(1).lower()
            if any(token in module for token in FORBIDDEN_IMPORT_TOKENS):
                offenders.append(f"{path.name}: import of {match.group(1)!r}")

    assert not offenders, f"agents modules must not import vendor/app-specific packages: {offenders}"


def test_agents_source_never_branches_on_a_literal_agent_id():
    offenders = [path.name for path in _agents_source_files() if _LITERAL_ID_BRANCH.search(path.read_text())]
    assert not offenders, f"agents/ must not hard-code agent id branches (rule 5): {offenders}"
