"""Shared async client factory and Jinja2 template environment."""

from __future__ import annotations

import os
from pathlib import Path

from anthropic import AsyncAnthropic
from anthropic.types import Message
from jinja2 import Environment, FileSystemLoader


def extract_text(response: Message) -> str:
    """Return the text of the first TextBlock in a Messages response.

    Thinking-enabled models (e.g. claude-sonnet-5) put a ThinkingBlock at
    content[0], so `response.content[0].text` raises AttributeError.
    All research stages parse model output through this helper.
    """
    for block in response.content:
        if block.type == "text":
            return block.text
    raise ValueError(
        f"Response contains no text block (stop_reason={response.stop_reason!r})"
    )


def get_async_client(api_key: str | None = None) -> AsyncAnthropic:
    """Return an AsyncAnthropic client.

    Uses ANTHROPIC_API_KEY env var by default.
    All research functions call this factory — never instantiate the client directly.
    """
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise EnvironmentError(
            "ANTHROPIC_API_KEY is not set. "
            "Export it via `export ANTHROPIC_API_KEY=sk-...` "
            "or pass api_key= to ResearchConfig."
        )
    client = AsyncAnthropic(api_key=key)
    # Research stages are structured extraction, not open-ended reasoning. Extended
    # thinking is default-ON for some models (e.g. claude-sonnet-5); it puts a
    # ThinkingBlock before the answer (breaking first-text-block parsing) and can
    # consume the entire max_tokens budget before any text is emitted
    # (stop_reason='max_tokens', no text block). Disable it once, at the factory, so
    # every research call gets a clean text-only response. Callers may still opt in
    # by passing an explicit `thinking=` argument.
    _create = client.messages.create

    async def _create_without_thinking(*args, **kwargs):  # type: ignore[no-untyped-def]
        kwargs.setdefault("thinking", {"type": "disabled"})
        return await _create(*args, **kwargs)

    client.messages.create = _create_without_thinking  # type: ignore[method-assign]
    return client


def get_template_env() -> Environment:
    """Return a Jinja2 Environment pointing at research/prompts/.

    Templates use {% include '_partials/...' %} for shared protocol sections.
    """
    prompts_dir = Path(__file__).parent / "prompts"
    return Environment(
        loader=FileSystemLoader(str(prompts_dir)),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
