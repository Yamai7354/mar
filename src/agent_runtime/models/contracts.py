"""ModelMessage / ModelRequest / ModelResponse / ModelResponseChunk / ModelCapabilities —
the generic model-call contracts (AR-005).

Deliberately vendor-neutral: no field here assumes OpenAI's, Ollama's,
llama.cpp's, or any other SDK's request/response shape. A provider adapter
translates to and from these at its own boundary; core runtime code never
sees a vendor-specific type (project rule 9).

``ModelResponse``/``ModelResponseChunk`` reuse AR-001's ``UsageRecord``
rather than inventing a parallel usage shape, so model usage rolls up
through the same ``RunResult.usage`` aggregation everything else does.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import UsageRecord


class ModelMessage(BaseModel):
    """One turn in a model conversation.

    ``role`` is a plain string, not an enum — the runtime doesn't own a
    fixed chat-role vocabulary (``"system"``/``"user"``/``"assistant"``/
    ``"tool"`` are conventional, not enforced here); that's for the
    execution layer built on top of this to decide.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    role: str
    content: Any = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelRequest(BaseModel):
    """A generation request against a resolved ``ModelProvider``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    messages: list[ModelMessage] = Field(default_factory=list)
    model: str | None = Field(
        default=None,
        description="Sub-model selector for providers hosting more than one model. None means the provider's default.",
    )
    tools: list[dict[str, Any]] | None = Field(
        default=None,
        description=(
            "Tool schemas the model may call, for tool-capable models. Kept as raw "
            "dicts rather than importing a Tool contract: AR-006 owns the real Tool "
            "type, and core model contracts must not depend on it."
        ),
    )
    response_schema: dict[str, Any] | None = Field(
        default=None,
        description="Requested structured-output JSON schema, honored only if the provider supports it.",
    )
    max_tokens: int | None = None
    temperature: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelResponse(BaseModel):
    """The result of a (non-streamed) generation call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    content: Any = None
    tool_calls: list[dict[str, Any]] | None = None
    structured_output: dict[str, Any] | None = None
    usage: UsageRecord = Field(default_factory=UsageRecord)
    finish_reason: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelResponseChunk(BaseModel):
    """One increment of a streamed generation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    delta: Any = None
    tool_call_delta: dict[str, Any] | None = None
    is_final: bool = False
    usage: UsageRecord | None = Field(
        default=None, description="Populated on the final chunk, if the provider reports usage."
    )
    finish_reason: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelCapabilities(BaseModel):
    """What a provider (or a specific model within it) can do.

    Lets callers check support once (``provider.capabilities.supports_x``)
    instead of probing behavior. Streaming is additionally a structural
    capability — see ``StreamingModelProvider`` in ``provider.py`` — since
    it needs a different method, not just a different flag.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    supports_streaming: bool = False
    supports_structured_output: bool = False
    supports_tools: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
