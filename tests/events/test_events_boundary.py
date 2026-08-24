"""Spot-check mirroring tests/kernel/test_kernel_boundary.py and
tests/agents/test_agents_boundary.py, scoped to events/*.py: no vendor or
application-specific imports. The full automated architectural boundary
suite is AR-020's job.
"""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime.events as events_package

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


def test_events_source_imports_nothing_vendor_or_app_specific():
    events_dir = Path(events_package.__file__).parent
    files = sorted(events_dir.glob("*.py"))
    assert files, "expected events/*.py source files to exist"

    offenders: list[str] = []
    for path in files:
        text = path.read_text()
        for match in _IMPORT_LINE.finditer(text):
            module = match.group(1).lower()
            if any(token in module for token in FORBIDDEN_IMPORT_TOKENS):
                offenders.append(f"{path.name}: import of {match.group(1)!r}")

    assert not offenders, f"events modules must not import vendor/app-specific packages: {offenders}"
