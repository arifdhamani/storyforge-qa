from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["positive", "negative", "boundary", "security", "accessibility"]
Priority = Literal["High", "Medium", "Low"]
Status = Literal["draft", "approved", "rejected"]
Engine = Literal["auto", "rules", "anthropic", "openai", "gemini"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProjectIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    jira_key: str | None = Field(default=None, max_length=20)


class ProjectOut(ORM):
    id: int
    name: str
    jira_key: str | None
    story_count: int = 0


class StoryIn(BaseModel):
    key: str | None = Field(default=None, max_length=30)
    title: str = Field(min_length=3, max_length=200)
    description: str = ""
    acceptance_criteria: str = ""
    priority: Priority = "Medium"


class StoryPatch(BaseModel):
    key: str | None = None
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = None
    acceptance_criteria: str | None = None
    priority: Priority | None = None


class Criterion(BaseModel):
    id: str
    text: str


class TestCaseIn(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    kind: Kind = "positive"
    priority: Priority = "Medium"
    ac_refs: list[str] = []
    gherkin: str = Field(min_length=5)


class TestCasePatch(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=250)
    kind: Kind | None = None
    priority: Priority | None = None
    ac_refs: list[str] | None = None
    gherkin: str | None = None
    status: Status | None = None


class TestCaseOut(ORM):
    __test__ = False

    id: int
    story_id: int
    title: str
    kind: str
    priority: str
    ac_refs: list[str]
    gherkin: str
    status: str
    source: str
    created_at: datetime


class RunOut(ORM):
    id: int
    engine: str
    model: str | None
    cases_created: int
    duplicates_skipped: int
    duration_ms: int
    error: str | None
    created_at: datetime


class StorySummary(ORM):
    id: int
    project_id: int
    key: str | None
    title: str
    priority: str
    updated_at: datetime
    criteria_count: int = 0
    case_count: int = 0
    approved_count: int = 0
    coverage_pct: int = 0


class StoryOut(StorySummary):
    description: str
    acceptance_criteria: str
    criteria: list[Criterion]
    test_cases: list[TestCaseOut]
    runs: list[RunOut]


class GenerateIn(BaseModel):
    engine: Engine = "auto"


class TraceRow(BaseModel):
    criterion: Criterion
    case_ids: list[int]
    approved_case_ids: list[int]
    covered: bool


class Traceability(BaseModel):
    story_id: int
    rows: list[TraceRow]
    coverage_pct: int
    uncovered: list[str]
    by_kind: dict[str, int]
    orphan_case_ids: list[int]  # cases that reference no existing AC
