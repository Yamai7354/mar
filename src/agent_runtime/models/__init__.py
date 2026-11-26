"""AR-005: Model provider abstraction and registry.

Exposes the vendor-neutral model-call contracts (``ModelMessage``,
``ModelRequest``, ``ModelResponse``, ``ModelResponseChunk``,
``ModelCapabilities``), the ``ModelProvider``/``StreamingModelProvider``
protocols every backend implements, ``ModelRegistry`` (resolves
``model_id -> ModelProvider``, matching ``AgentDefinition.model``, AR-003),
and ``FakeModelProvider`` — a real, dependency-free implementation for
tests and demos.

Core runtime code depends only on these; nothing here imports OpenAI,
Ollama, llama.cpp, vLLM, or any other vendor SDK (project rule 9). A real
backend is wired in by registering its own ``ModelProvider`` implementation
with a ``ModelRegistry`` — this package never branches on which one.
"""

from agent_runtime.models.contracts import (
    ModelCapabilities,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ModelResponseChunk,
)
from agent_runtime.models.embeddings import EmbeddingProvider, EmbeddingRequest, EmbeddingResponse
from agent_runtime.models.fakes import FakeModelProvider
from agent_runtime.models.logging import (
    LoggingEmbeddingProvider,
    LoggingModelProvider,
    PromptRecord,
    PromptSink,
)
from agent_runtime.models.metered import (
    MeteredEmbeddingProvider,
    MeteredModelProvider,
    ProviderCallError,
    classify_provider_error,
)
from agent_runtime.models.provider import ModelProvider, StreamingModelProvider
from agent_runtime.models.registry import DuplicateModelError, ModelNotFoundError, ModelRegistry

__all__ = [
    "DuplicateModelError",
    "EmbeddingProvider",
    "EmbeddingRequest",
    "EmbeddingResponse",
    "FakeModelProvider",
    "LoggingEmbeddingProvider",
    "LoggingModelProvider",
    "MeteredEmbeddingProvider",
    "MeteredModelProvider",
    "ModelCapabilities",
    "ModelMessage",
    "ModelNotFoundError",
    "ModelProvider",
    "ModelRegistry",
    "ModelRequest",
    "ModelResponse",
    "ModelResponseChunk",
    "PromptRecord",
    "PromptSink",
    "ProviderCallError",
    "StreamingModelProvider",
    "classify_provider_error",
]
