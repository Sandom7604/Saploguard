from types import SimpleNamespace

import pytest

from ai.assistant import _extract_candidate_text


def part(text=None, thought=False, **extra):
    return SimpleNamespace(text=text, thought=thought, **extra)


def test_extracts_text_and_ignores_non_text_and_thought_parts():
    response = SimpleNamespace(candidates=[SimpleNamespace(
        content=SimpleNamespace(parts=[
            part(text="internal reasoning", thought=True),
            part(text=None, function_call={"name": "some_tool"}),
            part(text="Keep the soil lightly moist."),
            part(text="Check drainage too."),
        ]),
        finish_reason="STOP",
        safety_ratings=None,
    )])
    assert _extract_candidate_text(response) == "Keep the soil lightly moist.\nCheck drainage too."


def test_uses_only_first_candidate():
    response = SimpleNamespace(candidates=[
        SimpleNamespace(content=SimpleNamespace(parts=[part(text="First answer")]), finish_reason="STOP"),
        SimpleNamespace(content=SimpleNamespace(parts=[part(text="Second answer")]), finish_reason="STOP"),
    ])
    assert _extract_candidate_text(response) == "First answer"


def test_explains_prompt_block_without_candidates():
    response = SimpleNamespace(candidates=[], prompt_feedback=SimpleNamespace(block_reason="SAFETY"))
    with pytest.raises(RuntimeError, match="blocked the prompt"):
        _extract_candidate_text(response)


def test_explains_empty_candidate_with_finish_reason():
    response = SimpleNamespace(candidates=[SimpleNamespace(
        content=SimpleNamespace(parts=[part(text=None, function_call={"name": "tool"})]),
        finish_reason="SAFETY",
        safety_ratings=["blocked"],
    )])
    with pytest.raises(RuntimeError, match="finish reason: SAFETY"):
        _extract_candidate_text(response)
