from __future__ import annotations

import re
import time

from sqlalchemy.orm import Session

from app.config import Settings
from app.generators import llm, rules
from app.generators.rules import Draft
from app.models import GenerationRun, Story, TestCase
from app.services.criteria import parse_criteria


class GenerationFailed(Exception):
    def __init__(self, run: GenerationRun):
        super().__init__(run.error)
        self.run = run


def resolve_engine(requested: str, s: Settings) -> str:
    available = llm.available_engines(s)
    if requested == "auto":
        preferred = s.llm_provider if s.llm_provider != "auto" else None
        if preferred and preferred in available:
            return preferred
        # first configured LLM, otherwise rules
        return next((e for e in ("anthropic", "openai", "gemini") if e in available), "rules")
    if requested not in available:
        raise ValueError(f"Engine '{requested}' is not configured. Available: {', '.join(available)}")
    return requested


async def generate_for_story(db: Session, story: Story, engine: str, s: Settings) -> GenerationRun:
    criteria = parse_criteria(story.acceptance_criteria)
    started = time.perf_counter()
    run = GenerationRun(story_id=story.id, engine=engine)

    try:
        if engine == "rules":
            drafts = rules.generate(story.title, story.description, criteria)
        else:
            prompt = llm.build_prompt(story.title, story.description, criteria)
            text, run.model = await llm.complete(engine, prompt, s)
            drafts = llm.parse_response(text, {c.id for c in criteria})
    except llm.LLMError as exc:
        run.error = str(exc)
        run.duration_ms = int((time.perf_counter() - started) * 1000)
        db.add(run)
        db.commit()
        raise GenerationFailed(run) from exc

    created, skipped = 0, 0
    existing = [tc.title for tc in story.test_cases]
    for draft in drafts:
        if is_duplicate(draft.title, existing):
            skipped += 1
            continue
        db.add(_to_model(story.id, draft, engine))
        existing.append(draft.title)
        created += 1

    run.cases_created = created
    run.duplicates_skipped = skipped
    run.duration_ms = int((time.perf_counter() - started) * 1000)
    db.add(run)
    db.commit()
    db.refresh(story)
    return run


def _to_model(story_id: int, d: Draft, source: str) -> TestCase:
    return TestCase(story_id=story_id, title=d.title, kind=d.kind, priority=d.priority,
                    ac_refs=d.ac_refs, gherkin=d.gherkin, source=source)


def _words(title: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", title.lower())) - {"the", "a", "an", "is", "are", "of", "to", "and"}


def is_duplicate(title: str, existing: list[str], threshold: float = 0.8) -> bool:
    """Jaccard similarity on title words. Regenerating shouldn't double the suite."""
    words = _words(title)
    if not words:
        return False
    for other in existing:
        o = _words(other)
        if o and len(words & o) / len(words | o) >= threshold:
            return True
    return False
