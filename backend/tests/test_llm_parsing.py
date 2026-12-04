import json

import pytest

from app.generators.llm import LLMError, build_prompt, parse_response
from app.schemas import Criterion


def test_prompt_lists_criteria_ids():
    prompt = build_prompt("Login", "desc", [Criterion(id="AC1", text="x"), Criterion(id="AC2", text="y")])
    assert "AC1: x\nAC2: y" in prompt


def test_parses_fenced_json_and_cleans_fields():
    payload = {"test_cases": [
        {"title": "Valid login", "kind": "Positive", "priority": "high", "ac_refs": ["ac1", "AC9"],
         "gherkin": "Scenario: x\nGiven a\nWhen b\nThen c"},
        {"title": "x", "kind": "positive", "gherkin": ""},  # invalid: dropped
        {"title": "Too long name", "kind": "boundary-value", "ac_refs": ["AC2"], "gherkin": "Given a\nThen b"},
    ]}
    drafts = parse_response(f"Here you go:\n```json\n{json.dumps(payload)}\n```", {"AC1", "AC2"})
    assert [(d.kind, d.priority, d.ac_refs) for d in drafts] == [
        ("positive", "High", ["AC1"]), ("boundary", "Medium", ["AC2"])]
    assert drafts[0].gherkin == "Given a\nWhen b\nThen c"


@pytest.mark.parametrize("text", ["no json here", '{"test_cases": []}', "{broken"])
def test_unusable_responses_raise(text):
    with pytest.raises(LLMError):
        parse_response(text, {"AC1"})
