from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.config import Settings, get_settings
from app.db import get_db
from app.generators.llm import available_engines
from app.models import Project, Story, TestCase
from app.schemas import (
    GenerateIn,
    ProjectIn,
    ProjectOut,
    RunOut,
    StoryIn,
    StoryOut,
    StoryPatch,
    StorySummary,
    TestCaseIn,
    TestCaseOut,
    TestCasePatch,
    Traceability,
)
from app.services import exporters, traceability
from app.services.criteria import parse_criteria
from app.services.generation import GenerationFailed, generate_for_story, resolve_engine

router = APIRouter(prefix="/api")


# ---------- helpers ----------

def _story(db: Session, story_id: int) -> Story:
    story = db.scalars(
        select(Story).where(Story.id == story_id).options(selectinload(Story.test_cases), selectinload(Story.runs))
    ).first()
    if not story:
        raise HTTPException(404, "Story not found")
    return story


def _summary_fields(story: Story) -> dict:
    trace = traceability.build(story)
    live = [tc for tc in story.test_cases if tc.status != "rejected"]
    return {
        "criteria_count": len(trace.rows),
        "case_count": len(live),
        "approved_count": sum(tc.status == "approved" for tc in live),
        "coverage_pct": trace.coverage_pct,
    }


def _story_out(story: Story) -> StoryOut:
    return StoryOut.model_validate({
        **StorySummary.model_validate(story).model_dump(),
        **_summary_fields(story),
        "description": story.description,
        "acceptance_criteria": story.acceptance_criteria,
        "criteria": parse_criteria(story.acceptance_criteria),
        "test_cases": story.test_cases,
        "runs": story.runs[:10],
    })


# ---------- meta ----------

@router.get("/engines")
def engines(s: Settings = Depends(get_settings)) -> dict:
    return {"available": available_engines(s), "default": resolve_engine("auto", s)}


# ---------- projects ----------

@router.get("/projects", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    rows = db.execute(
        select(Project, func.count(Story.id)).outerjoin(Story).group_by(Project.id).order_by(Project.name)
    ).all()
    return [ProjectOut(id=p.id, name=p.name, jira_key=p.jira_key, story_count=n) for p, n in rows]


@router.post("/projects", response_model=ProjectOut, status_code=201)
def create_project(body: ProjectIn, db: Session = Depends(get_db)):
    project = Project(**body.model_dump())
    db.add(project)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, f"A project named '{body.name}' already exists") from exc
    return ProjectOut(id=project.id, name=project.name, jira_key=project.jira_key)


# ---------- stories ----------

@router.get("/projects/{project_id}/stories", response_model=list[StorySummary])
def list_stories(project_id: int, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Project not found")
    stories = db.scalars(
        select(Story).where(Story.project_id == project_id)
        .options(selectinload(Story.test_cases)).order_by(Story.updated_at.desc())
    ).all()
    return [StorySummary.model_validate({**StorySummary.model_validate(s).model_dump(), **_summary_fields(s)})
            for s in stories]


@router.post("/projects/{project_id}/stories", response_model=StoryOut, status_code=201)
def create_story(project_id: int, body: StoryIn, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(404, "Project not found")
    story = Story(project_id=project_id, **body.model_dump())
    db.add(story)
    db.commit()
    return _story_out(_story(db, story.id))


@router.get("/stories/{story_id}", response_model=StoryOut)
def get_story(story_id: int, db: Session = Depends(get_db)):
    return _story_out(_story(db, story_id))


@router.patch("/stories/{story_id}", response_model=StoryOut)
def update_story(story_id: int, body: StoryPatch, db: Session = Depends(get_db)):
    story = _story(db, story_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(story, field, value)
    db.commit()
    return _story_out(_story(db, story_id))


@router.delete("/stories/{story_id}", status_code=204)
def delete_story(story_id: int, db: Session = Depends(get_db)):
    db.delete(_story(db, story_id))
    db.commit()
    return Response(status_code=204)


@router.post("/stories/{story_id}/generate", response_model=RunOut)
async def generate(story_id: int, body: GenerateIn, db: Session = Depends(get_db),
                   s: Settings = Depends(get_settings)):
    story = _story(db, story_id)
    if not parse_criteria(story.acceptance_criteria):
        raise HTTPException(422, "Add acceptance criteria before generating tests")
    try:
        engine = resolve_engine(body.engine, s)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        return await generate_for_story(db, story, engine, s)
    except GenerationFailed as exc:
        raise HTTPException(502, exc.run.error) from exc


@router.get("/stories/{story_id}/traceability", response_model=Traceability)
def get_traceability(story_id: int, db: Session = Depends(get_db)):
    return traceability.build(_story(db, story_id))


EXPORTS = {
    "feature": ("text/plain; charset=utf-8", "feature"),
    "playwright": ("text/plain; charset=utf-8", "spec.ts"),
    "xray-csv": ("text/csv; charset=utf-8", "csv"),
}


@router.get("/stories/{story_id}/export/{fmt}")
def export_story(story_id: int, fmt: str, include_drafts: bool = Query(False), db: Session = Depends(get_db)):
    if fmt not in EXPORTS:
        raise HTTPException(404, f"Unknown format. Use one of: {', '.join(EXPORTS)}")
    story = _story(db, story_id)
    body = {
        "feature": lambda: exporters.to_feature(story, include_drafts),
        "playwright": lambda: exporters.to_playwright(story, include_drafts),
        "xray-csv": lambda: exporters.to_xray_csv([story], include_drafts),
    }[fmt]()
    media, ext = EXPORTS[fmt]
    name = f"{exporters.safe_filename(story.key or story.title)}.{ext}"
    return Response(body, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/projects/{project_id}/export/xray-csv")
def export_project(project_id: int, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    stories = db.scalars(
        select(Story).where(Story.project_id == project_id).options(selectinload(Story.test_cases))
    ).all()
    name = f"{exporters.safe_filename(project.name)}-tests.csv"
    return Response(exporters.to_xray_csv(list(stories)), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ---------- test cases ----------

@router.post("/stories/{story_id}/test-cases", response_model=TestCaseOut, status_code=201)
def add_test_case(story_id: int, body: TestCaseIn, db: Session = Depends(get_db)):
    _story(db, story_id)
    tc = TestCase(story_id=story_id, source="manual", **body.model_dump())
    db.add(tc)
    db.commit()
    return tc


@router.patch("/test-cases/{case_id}", response_model=TestCaseOut)
def update_test_case(case_id: int, body: TestCasePatch, db: Session = Depends(get_db)):
    tc = db.get(TestCase, case_id)
    if not tc:
        raise HTTPException(404, "Test case not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(tc, field, value)
    db.commit()
    return tc


@router.post("/stories/{story_id}/test-cases/approve-all", response_model=StoryOut)
def approve_all(story_id: int, db: Session = Depends(get_db)):
    story = _story(db, story_id)
    for tc in story.test_cases:
        if tc.status == "draft":
            tc.status = "approved"
    db.commit()
    return _story_out(_story(db, story_id))


@router.delete("/test-cases/{case_id}", status_code=204)
def delete_test_case(case_id: int, db: Session = Depends(get_db)):
    tc = db.get(TestCase, case_id)
    if not tc:
        raise HTTPException(404, "Test case not found")
    db.delete(tc)
    db.commit()
    return Response(status_code=204)
