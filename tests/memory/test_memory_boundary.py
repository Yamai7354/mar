"""Spot-check that agent_runtime.memory stays free of vendor/app-specific
imports — in particular, no KGK: KGK-specific behavior belongs exclusively
in agent_runtime.adapters.kgk (AR-010), never here. Mirrors the other
subpackages' boundary spot-checks. The full automated architectural
boundary suite is AR-020's job.
"""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime.memory as memory_package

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


def test_memory_source_imports_nothing_vendor_or_app_specific():
    memory_dir = Path(memory_package.__file__).parent
    files = sorted(memory_dir.glob("*.py"))
    assert files, "expected memory/*.py source files to exist"

    offenders: list[str] = []
    for path in files:
        text = path.read_text()
        for match in _IMPORT_LINE.finditer(text):
            module = match.group(1).lower()
            if any(token in module for token in FORBIDDEN_IMPORT_TOKENS):
                offenders.append(f"{path.name}: import of {match.group(1)!r}")

    assert not offenders, f"memory modules must not import vendor/app-specific packages: {offenders}"
