from collections import Counter

from app.models import Story
from app.schemas import Traceability, TraceRow
from app.services.criteria import parse_criteria


def build(story: Story) -> Traceability:
    criteria = parse_criteria(story.acceptance_criteria)
    ids = {c.id for c in criteria}
    live = [tc for tc in story.test_cases if tc.status != "rejected"]

    rows = []
    for c in criteria:
        linked = [tc for tc in live if c.id in tc.ac_refs]
        approved = [tc.id for tc in linked if tc.status == "approved"]
        rows.append(TraceRow(criterion=c, case_ids=[tc.id for tc in linked],
                             approved_case_ids=approved, covered=bool(approved)))

    covered = sum(r.covered for r in rows)
    return Traceability(
        story_id=story.id,
        rows=rows,
        # coverage counts approved cases only: a draft nobody has reviewed isn't coverage yet
        coverage_pct=round(100 * covered / len(rows)) if rows else 0,
        uncovered=[r.criterion.id for r in rows if not r.covered],
        by_kind=dict(Counter(tc.kind for tc in live)),
        orphan_case_ids=[tc.id for tc in live if not set(tc.ac_refs) & ids],
    )
