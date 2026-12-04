"""LLM-backed test design. Asks the model for strict JSON and validates every field before
anything reaches the database; a model that invents AC ids or test kinds gets corrected or dropped."""
from __future__ import annotations

import json
import re

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.config import Settings
from app.generators.rules import Draft
from app.schemas import Criterion

KINDS = {"positive", "negative", "boundary", "security", "accessibility"}

PROMPT = """You are a senior QA engineer writing test cases for the user story below.

Rules:
- Cover every acceptance criterion with at least one positive test.
- Add negative, boundary-value, security and accessibility tests only where the story makes them relevant.
- Use boundary value analysis for every numeric limit (just below, on, just above).
- Write Gherkin steps only (Given/When/Then/And). Do not include the "Scenario:" line.
  For data-driven cases end with an "Examples:" table.
- Reference criteria only by the ids given (AC1, AC2, ...).
- Do not invent requirements that are not in the story.
- 4 to 12 test cases in total. Titles under 100 characters, written as the expected behaviour.

Return ONLY JSON in this shape, no prose:
{{"test_cases": [{{"title": "...", "kind": "positive|negative|boundary|security|accessibility",
"priority": "High|Medium|Low", "ac_refs": ["AC1"], "gherkin": "Given ...\\nWhen ...\\nThen ..."}}]}}

STORY: {title}
{description}

ACCEPTANCE CRITERIA:
{criteria}
"""


class LLMError(Exception):
    pass


class _Case(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    kind: str
    priority: str = "Medium"
    ac_refs: list[str] = []
    gherkin: str = Field(min_length=5)

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str) -> str:
        v = v.lower().strip()
        return v if v in KINDS else ("boundary" if "bound" in v else "negative" if "neg" in v else "positive")

    @field_validator("priority")
    @classmethod
    def _priority(cls, v: str) -> str:
        v = v.capitalize()
        return v if v in {"High", "Medium", "Low"} else "Medium"

    @field_validator("gherkin")
    @classmethod
    def _gherkin(cls, v: str) -> str:
        lines = [ln for ln in v.strip().splitlines() if not ln.strip().lower().startswith("scenario")]
        return "\n".join(lines)


def build_prompt(title: str, description: str, criteria: list[Criterion]) -> str:
    crit = "\n".join(f"{c.id}: {c.text}" for c in criteria) or "(none given)"
    return PROMPT.format(title=title, description=description or "(no description)", criteria=crit)


def parse_response(text: str, valid_refs: set[str]) -> list[Draft]:
    # models sometimes wrap JSON in ```json fences or add a sentence before it
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise LLMError("Model response contained no JSON object")
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise LLMError(f"Model returned invalid JSON: {exc}") from exc

    drafts = []
    for raw in payload.get("test_cases", []):
        try:
            case = _Case.model_validate(raw)
        except ValidationError:
            continue  # skip one bad item rather than failing the whole batch
        refs = [r.upper().replace(" ", "") for r in case.ac_refs]
        refs = [r for r in refs if r in valid_refs]
        drafts.append(Draft(title=case.title, kind=case.kind, priority=case.priority,
                            ac_refs=refs, gherkin=case.gherkin))
    if not drafts:
        raise LLMError("Model returned no usable test cases")
    return drafts


async def complete(engine: str, prompt: str, s: Settings) -> tuple[str, str]:
    """Returns (text, model). One non-streaming call per provider."""
    async with httpx.AsyncClient(timeout=s.llm_timeout_s) as client:
        if engine == "anthropic":
            r = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": s.anthropic_api_key or "", "anthropic-version": "2023-06-01"},
                json={"model": s.anthropic_model, "max_tokens": 4000,
                      "messages": [{"role": "user", "content": prompt}]},
            )
            _raise(engine, r)
            return "".join(b.get("text", "") for b in r.json()["content"]), s.anthropic_model
        if engine == "openai":
            r = await client.post(
                f"{s.openai_base_url}/chat/completions",
                headers={"authorization": f"Bearer {s.openai_api_key}"},
                json={"model": s.openai_model, "response_format": {"type": "json_object"},
                      "messages": [{"role": "user", "content": prompt}]},
            )
            _raise(engine, r)
            return r.json()["choices"][0]["message"]["content"], s.openai_model
        if engine == "gemini":
            r = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{s.gemini_model}:generateContent",
                headers={"x-goog-api-key": s.gemini_api_key or ""},
                json={"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                      "generationConfig": {"responseMimeType": "application/json"}},
            )
            _raise(engine, r)
            parts = r.json()["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts if not p.get("thought")), s.gemini_model
    raise LLMError(f"Unknown engine {engine}")


def _raise(engine: str, r: httpx.Response) -> None:
    if r.is_success:
        return
    try:
        detail = r.json().get("error", {}).get("message") or r.text
    except ValueError:
        detail = r.text
    raise LLMError(f"{engine} returned HTTP {r.status_code}: {detail[:300]}")


def available_engines(s: Settings) -> list[str]:
    engines = ["rules"]
    if s.anthropic_api_key:
        engines.append("anthropic")
    if s.openai_api_key:
        engines.append("openai")
    if s.gemini_api_key:
        engines.append("gemini")
    return engines
