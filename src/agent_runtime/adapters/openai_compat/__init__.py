"""OpenAI-compatible HTTP adapter for local model providers (LM Studio, vLLM, etc.)."""

from __future__ import annotations

from agent_runtime.adapters.openai_compat.chat import OpenAICompatChatProvider
from agent_runtime.adapters.openai_compat.embeddings import OpenAICompatEmbeddingProvider
from agent_runtime.adapters.openai_compat.endpoint import local_endpoint

__all__ = [
    "OpenAICompatChatProvider",
    "OpenAICompatEmbeddingProvider",
    "local_endpoint",
]
