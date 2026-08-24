"""Spot-check that agent_runtime.context stays free of vendor/app-specific
imports. Mirrors the other subpackages' boundary spot-checks. The full
automated architectural boundary suite is AR-020's job.
"""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime.context as context_package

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


def test_context_source_imports_nothing_vendor_or_app_specific():
    context_dir = Path(context_package.__file__).parent
    files = sorted(context_dir.glob("*.py"))
    assert files, "expected context/*.py source files to exist"

    offenders: list[str] = []
    for path in files:
        text = path.read_text()
        for match in _IMPORT_LINE.finditer(text):
            module = match.group(1).lower()
            if any(token in module for token in FORBIDDEN_IMPORT_TOKENS):
                offenders.append(f"{path.name}: import of {match.group(1)!r}")

    assert not offenders, f"context modules must not import vendor/app-specific packages: {offenders}"
