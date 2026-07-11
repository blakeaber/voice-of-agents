"""Tests for research/client.py::extract_text — thinking-safe response parsing.

Thinking-enabled models (e.g. claude-sonnet-5) return a ThinkingBlock as
response.content[0], so `response.content[0].text` raises AttributeError.
Every stage must go through extract_text instead.
"""

from types import SimpleNamespace

import pytest
from anthropic.types import TextBlock, ThinkingBlock

from voice_of_agents.research.client import extract_text
from voice_of_agents.research.product_research import (
    _parse_hypothesis_scores,
    _parse_segments,
)


def _response(*blocks, stop_reason="end_turn"):
    return SimpleNamespace(content=list(blocks), stop_reason=stop_reason)


def _text(text: str) -> TextBlock:
    return TextBlock(type="text", text=text)


def _thinking(thinking: str = "hmm") -> ThinkingBlock:
    return ThinkingBlock(type="thinking", thinking=thinking, signature="sig")


class TestExtractText:
    def test_plain_text_response(self):
        assert extract_text(_response(_text("hello"))) == "hello"

    def test_skips_leading_thinking_block(self):
        response = _response(_thinking(), _text("the answer"))
        assert extract_text(response) == "the answer"

    def test_returns_first_text_block(self):
        response = _response(_thinking(), _text("first"), _text("second"))
        assert extract_text(response) == "first"

    def test_raises_when_no_text_block(self):
        with pytest.raises(ValueError, match="max_tokens"):
            extract_text(_response(_thinking(), stop_reason="max_tokens"))

    def test_raises_on_empty_content(self):
        with pytest.raises(ValueError):
            extract_text(_response())


class TestParseWarnsOnUnparseable:
    def test_hypothesis_scores_warn_on_invalid_yaml(self):
        with pytest.warns(UserWarning, match="hypothesis scor"):
            assert _parse_hypothesis_scores("key: [unclosed") == []

    def test_hypothesis_scores_warn_on_non_mapping(self):
        with pytest.warns(UserWarning, match="hypothesis scor"):
            assert _parse_hypothesis_scores("just some prose, not YAML") == []

    def test_hypothesis_scores_warn_on_missing_key(self):
        with pytest.warns(UserWarning, match="hypothesis scor"):
            assert _parse_hypothesis_scores("other_key: 1") == []

    def test_hypothesis_scores_no_warning_on_valid_yaml(self, recwarn):
        raw = (
            "```yaml\n"
            "scores:\n"
            "  - hypothesis_id: H1\n"
            "    verdict: supports\n"
            "```"
        )
        scores = _parse_hypothesis_scores(raw)
        assert len(scores) == 1
        assert not recwarn.list

    def test_segments_warn_on_invalid_yaml(self):
        with pytest.warns(UserWarning, match="segment"):
            assert _parse_segments("key: [unclosed") == []

    def test_segments_warn_on_non_mapping(self):
        with pytest.warns(UserWarning, match="segment"):
            assert _parse_segments("just some prose") == []

    def test_segments_no_warning_on_valid_yaml(self, recwarn):
        raw = "```yaml\nsegments:\n  - name: seg-a\n```"
        segments = _parse_segments(raw)
        assert len(segments) == 1
        assert not recwarn.list
