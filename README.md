# storyforge

[![CI](https://github.com/arifdhamani/storyforge-qa/actions/workflows/ci.yml/badge.svg)](https://github.com/arifdhamani/storyforge-qa/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/FastAPI-Python%203.12-009688)
![React](https://img.shields.io/badge/React-TypeScript-3178C6)

**Turn user stories into reviewed, traceable test cases.** Paste a story and its acceptance criteria,
generate test cases (with an LLM or the offline rule engine), review them like a pull request, and
export what you approved as Gherkin, Playwright specs or an Xray CSV for Jira.

![story view](docs/story-view.png)

## The problem

In most agile teams the slowest part of testing a story isn't running the tests. It's the first
hour: reading the acceptance criteria, working out the boundary values, writing the negative paths,
then copying everything into a test management tool and linking it back to the story so someone can
prove coverage at release time.

AI can draft that first pass, but pasting into a chatbot gives you a wall of text with no review step,
no link to the criteria, and no way to tell what was actually checked. storyforge puts structure
around it:

1. **Criteria are parsed into IDs** (`AC1`, `AC2`…) from whatever format the story uses.
2. **Every generated test must reference the criteria it covers.** References to criteria that don't
   exist are dropped; tests that end up linked to nothing are flagged as orphans.
3. **Nothing counts until a person approves it.** Coverage % only counts approved tests, and
   exports only include approved tests unless you ask for drafts.
4. **Regenerating doesn't double your suite.** New drafts that duplicate an existing title (word-level
   Jaccard ≥ 0.8) are skipped and counted in the run history.

## Generation engines

| Engine | Needs | What it does |
|---|---|---|
| `rules` | nothing | Deterministic test design: one happy path per criterion; boundary value analysis for every limit it finds (`between $0.01 and $3,000`, `up to 50 characters`, `at least 6`); empty-field checks for required fields; invalid-format tables for emails; security cases for sign-in stories; a keyboard and screen reader case for UI stories. |
| `anthropic` / `openai` / `gemini` | an API key | Sends the story with a strict JSON contract. The response is validated field by field (kind, priority, AC refs, Gherkin) and bad items are dropped rather than failing the batch. |

`auto` picks the first configured LLM and falls back to `rules`. The rule engine is also what CI and
the tests use, so the whole app works with no keys and no network.

Example: the rule engine on *"Transfers must be between $0.01 and $3,000.00 per transaction"*
produces

```gherkin
@AC2 @boundary @high
Scenario Outline: Boundary values for $0.01 to $3,000 (AC2)
  Given the preconditions for this criterion are met
  When the user enters <value>
  Then the value is <result>

  Examples:
    | value     | result   |
    | $0        | rejected |
    | $0.01     | accepted |
    | $1,500    | accepted |
    | $3,000    | accepted |
    | $3,000.01 | rejected |
```

## Exports

- **`.feature`**: tags for AC IDs, kind and priority; `Scenario Outline` when there's an Examples table.
- **Playwright spec skeleton**: one `test()` per case, one `test.step()` per Gherkin line, tagged
  `@AC1 @negative`, and marked `test.fixme()` so unimplemented tests show as skipped rather than passing.
- **Xray CSV**: matches the Xray Test Case Importer format for Cucumber tests, with `Requirement` set
  to the story key so Jira links the tests to the story on import.

## Run it

With Docker:

```bash
cp .env.example .env     # optional: add an LLM key
docker compose up --build
# open http://localhost:8080
```

Or for development:

```bash
# API
cd backend
pip install -e ".[dev]"
uvicorn app.main:app --reload          # http://localhost:8000/docs

# UI
cd frontend
npm install
npm run dev                            # http://localhost:5173 (proxies /api to :8000)
```

A demo project with three banking stories is seeded on first start (`SEED_DEMO=0` to disable).

## Architecture

```
frontend/  React 19 + TypeScript + Vite, no UI framework, served by nginx in Docker
backend/
  app/
    main.py               FastAPI app, lifespan creates tables + seeds demo data
    api/routes.py         REST endpoints (OpenAPI docs at /docs)
    models.py             SQLAlchemy 2.0: Project -> Story -> TestCase, GenerationRun
    schemas.py            Pydantic v2 request/response models
    services/
      criteria.py         acceptance-criteria parser (labels, lists, Given/When/Then blocks)
      generation.py       engine selection, dedupe, run logging
      traceability.py     AC x test matrix, coverage, orphans
      exporters.py        feature / Playwright / Xray CSV
    generators/
      rules.py            heuristic test design
      llm.py              prompt, provider calls (httpx), response validation
  tests/                  35 pytest tests: parser, rule engine, LLM response handling, full API
```

SQLite by default; set `DATABASE_URL` to a Postgres URL (and install `psycopg`) for shared use.

```mermaid
flowchart LR
  S[Story + ACs] --> P[criteria parser]
  P --> E{engine}
  E -->|rules| R[heuristics]
  E -->|LLM| L[prompt -> JSON -> validate]
  R & L --> D[dedupe] --> DB[(drafts)]
  DB --> V[human review] --> A[(approved)]
  A --> T[traceability + coverage]
  A --> X[.feature / Playwright / Xray]
```

## Tests

```bash
cd backend && pytest        # 35 tests
cd frontend && npm test     # vitest
```

CI runs both, then builds the Docker Compose stack and does a smoke test through the nginx proxy,
including a real generation call.

## What I'd add next

- Pull stories straight from Jira by JQL and push approved tests back via the Xray API
- Diff view when acceptance criteria change: which tests are now stale
- Per-team prompt templates (e.g. "always include a French-locale case")

## License

MIT
