"""Boundary spot-check for OpenAI-compatible adapter in MAR."""

from __future__ import annotations

import re
from pathlib import Path

import agent_runtime.adapters.openai_compat as openai_compat_package

FORBIDDEN_IMPORT_TOKENS = (
    "openai",
    "anthropic",
    "ollama",
    "llama_cpp",
    "vllm",
    "transformers",
    "mina",
    "jade",
    "kgk",
    "fastapi",
)

_ANY_IMPORT = re.compile(r"^\s*(?:import|from)\s+([\w.]+)", re.MULTILINE)


def _adapter_dir() -> Path:
    return Path(openai_compat_package.__file__).parent


def test_openai_compat_adapter_package_imports_successfully():
    assert hasattr(openai_compat_package, "OpenAICompatChatProvider")
    assert hasattr(openai_compat_package, "OpenAICompatEmbeddingProvider")
    assert hasattr(openai_compat_package, "local_endpoint")


def test_openai_compat_adapter_imports_no_vendor_sdks():
    adapter_dir = _adapter_dir()
    files = sorted(adapter_dir.glob("*.py"))
    assert files, "expected source files in adapters/openai_compat"

    offenders = []
    for path in files:
        text = path.read_text()
        for match in _ANY_IMPORT.finditer(text):
            module = match.group(1).lower()
            top_pkg = module.split(".")[0]
            if top_pkg in FORBIDDEN_IMPORT_TOKENS:
                offenders.append(f"{path.name}: import of {match.group(1)!r}")

    assert not offenders, f"adapters/openai_compat must use raw httpx, not vendor SDKs: {offenders}"
