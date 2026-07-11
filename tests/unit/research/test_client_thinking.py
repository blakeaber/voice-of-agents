"""get_async_client disables extended thinking by default for research calls.

Thinking is default-ON for some models (claude-sonnet-5), which breaks first-text
-block parsing and can exhaust max_tokens before any text is emitted. The factory
sets thinking=disabled on every call unless the caller passes it explicitly.
"""
import asyncio

import voice_of_agents.research.client as clientmod


class _FakeMessages:
    def __init__(self, captured):
        self._captured = captured

    async def create(self, **kwargs):
        self._captured.clear()
        self._captured.update(kwargs)
        return "response"


class _FakeClient:
    def __init__(self, api_key=None):
        self.captured: dict = {}
        self.messages = _FakeMessages(self.captured)


def test_factory_disables_thinking_by_default(monkeypatch):
    monkeypatch.setattr(clientmod, "AsyncAnthropic", _FakeClient)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    client = clientmod.get_async_client()
    asyncio.run(client.messages.create(model="m", max_tokens=10, messages=[]))
    assert client.captured["thinking"] == {"type": "disabled"}


def test_explicit_thinking_is_respected(monkeypatch):
    monkeypatch.setattr(clientmod, "AsyncAnthropic", _FakeClient)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    client = clientmod.get_async_client()
    asyncio.run(
        client.messages.create(
            model="m", max_tokens=10, messages=[],
            thinking={"type": "enabled", "budget_tokens": 1024},
        )
    )
    assert client.captured["thinking"]["type"] == "enabled"
