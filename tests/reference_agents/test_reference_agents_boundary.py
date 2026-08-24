"""Spot-check that agent_runtime.reference_agents stays free of vendor/app-
specific imports. Mirrors the other subpackages' boundary spot-checks. The
full automated architectural boundary suite is AR-020's job.
"""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime.reference_agents as reference_agents_package

FORBIDDEN_IMPORT_TOKENS = (
    "kgk",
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

_IMPORT_LINE = re.compile(r"^\s*(?:import|from)\s+([\w.]+)", re.MULTILINE)
_LITERAL_ID_BRANCH = re.compile(r"\b(?:agent_id|id|agent)\s*==\s*[\"']")


def _reference_agents_source_files() -> list[Path]:
    package_dir = Path(reference_agents_package.__file__).parent
    files = sorted(package_dir.glob("*.py"))
    assert files, "expected reference_agents/*.py source files to exist"
    return files


def test_reference_agents_source_imports_nothing_vendor_or_app_specific():
    offenders: list[str] = []
    for path in _reference_agents_source_files():
        text = path.read_text()
        for match in _IMPORT_LINE.finditer(text):
            module = match.group(1).lower()
            if any(token in module for token in FORBIDDEN_IMPORT_TOKENS):
                offenders.append(f"{path.name}: import of {match.group(1)!r}")

    assert not offenders, f"reference_agents modules must not import vendor/app-specific packages: {offenders}"


def test_reference_agents_never_branch_on_a_literal_agent_id():
    """Project rule 5: agents differ only through configuration/composition
    (which model/tool_bus/memory gateway a factory was given), never
    through code that special-cases a specific agent id."""
    offenders = [
        path.name for path in _reference_agents_source_files() if _LITERAL_ID_BRANCH.search(path.read_text())
    ]
    assert not offenders, f"reference_agents/ must not hard-code agent id branches (rule 5): {offenders}"
