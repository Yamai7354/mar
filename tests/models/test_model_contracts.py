import pytest
from pydantic import ValidationError

from agent_runtime.contracts import UsageRecord
from agent_runtime.models import (
    ModelCapabilities,
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ModelResponseChunk,
)


def test_model_message_minimal_creation():
    message = ModelMessage(role="user", content="hello")
    assert message.role == "user"
    assert message.content == "hello"
    assert message.metadata == {}


def test_model_message_is_frozen():
    message = ModelMessage(role="user", content="hello")
    with pytest.raises(ValidationError):
        message.role = "assistant"


def test_model_request_defaults():
    request = ModelRequest(messages=[ModelMessage(role="user", content="hi")])
    assert request.model is None
    assert request.tools is None
    assert request.response_schema is None
    assert request.max_tokens is None


def test_model_request_round_trips_through_json():
    request = ModelRequest(
        messages=[ModelMessage(role="system", content="be terse"), ModelMessage(role="user", content="hi")],
        model="local-model",
        tools=[{"name": "clock", "schema": {}}],
        response_schema={"type": "object"},
        max_tokens=100,
        temperature=0.2,
    )
    restored = ModelRequest.model_validate_json(request.model_dump_json())
    assert restored == request


def test_model_response_defaults_usage_to_zero_record():
    response = ModelResponse(content="hi there")
    assert isinstance(response.usage, UsageRecord)
    assert response.usage.model_calls == 0


def test_model_response_chunk_final_flag_and_optional_usage():
    chunk = ModelResponseChunk(delta="hi", is_final=False)
    assert chunk.usage is None

    final_chunk = ModelResponseChunk(delta="", is_final=True, usage=UsageRecord(model_calls=1))
    assert final_chunk.usage.model_calls == 1


def test_model_capabilities_defaults_to_no_support():
    capabilities = ModelCapabilities()
    assert capabilities.supports_streaming is False
    assert capabilities.supports_structured_output is False
    assert capabilities.supports_tools is False


def test_contracts_reject_unknown_fields():
    with pytest.raises(ValidationError):
        ModelRequest(messages=[], vendor_specific_field="nope")
