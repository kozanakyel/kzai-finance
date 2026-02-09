import pytest

from infra.llm.openai_service import OpenAIService
from infra.llm.perplexity_service import PerplexityService


class _FakeMessage:
    def __init__(self, content):
        self.content = content


class _FakeChoiceMessage:
    def __init__(self, content):
        self.message = _FakeMessage(content)


class _FakeChoiceDelta:
    def __init__(self, content):
        class Delta:
            pass

        self.delta = Delta()
        self.delta.content = content


class _FakeResponse:
    def __init__(self, content):
        self.choices = [_FakeChoiceMessage(content)]
        self.usage = {"total_tokens": 10}


class _FakeChunk:
    def __init__(self, content):
        self.choices = [_FakeChoiceDelta(content)]


class _FakeStream:
    def __init__(self, chunks):
        self._chunks = list(chunks)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._chunks:
            raise StopAsyncIteration
        return self._chunks.pop(0)


class _FakeCompletions:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


class _FakeChat:
    def __init__(self, responses):
        self.completions = _FakeCompletions(responses)


class _FakeClient:
    def __init__(self, responses):
        self.chat = _FakeChat(responses)


@pytest.mark.asyncio
async def test_openai_service_chat_and_stream():
    client = _FakeClient(
        [
            _FakeResponse(" hello "),
            _FakeStream([_FakeChunk("line1\n"), _FakeChunk("line2")]),
        ]
    )
    service = OpenAIService(client=client)

    result = await service.create_chat_completion(
        system_prompt="system",
        user_prompt="user",
    )
    assert result == "hello"

    streamed = [chunk async for chunk in service.stream_chat_completion("system", "user")]
    assert streamed == ["line1", "\n", "line2"]
    assert len(client.chat.completions.calls) == 2


@pytest.mark.asyncio
async def test_perplexity_service_chat_and_stream():
    client = _FakeClient(
        [
            _FakeResponse("summary"),
            _FakeStream([_FakeChunk("a"), _FakeChunk("b")]),
        ]
    )
    service = PerplexityService(client=client)

    result = await service.create_chat_completion(
        system_prompt="system",
        user_prompt="user",
    )
    assert result == "summary"

    streamed = [chunk async for chunk in service.stream_chat_completion("system", "user")]
    assert streamed == ["a", "b"]
    assert len(client.chat.completions.calls) == 2

