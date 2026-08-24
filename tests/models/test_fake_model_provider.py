from agent_runtime.models import FakeModelProvider, ModelMessage, ModelRequest


async def test_generate_echoes_last_message_content():
    provider = FakeModelProvider()
    request = ModelRequest(messages=[ModelMessage(role="user", content="hello world")])

    response = await provider.generate(request)

    assert response.content == "hello world"
    assert response.finish_reason == "stop"
    assert response.usage.model_calls == 1
    assert response.usage.prompt_tokens == 2
    assert response.usage.completion_tokens == 2


async def test_response_prefix_is_applied():
    provider = FakeModelProvider(response_prefix="echo: ")
    request = ModelRequest(messages=[ModelMessage(role="user", content="hi")])

    response = await provider.generate(request)

    assert response.content == "echo: hi"


async def test_empty_messages_produces_empty_reply():
    provider = FakeModelProvider()
    response = await provider.generate(ModelRequest(messages=[]))
    assert response.content == ""


async def test_stream_reconstructs_the_same_content_as_generate():
    provider = FakeModelProvider()
    request = ModelRequest(messages=[ModelMessage(role="user", content="hello there friend")])

    generated = await provider.generate(request)
    chunks = [chunk async for chunk in provider.stream(request)]

    reconstructed = "".join(chunk.delta for chunk in chunks)
    assert reconstructed == generated.content
    assert chunks[-1].is_final is True
    assert chunks[-1].usage is not None
    assert all(not c.is_final for c in chunks[:-1])
