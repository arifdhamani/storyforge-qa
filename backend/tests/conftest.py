import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SEED_DEMO"] = "0"
for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
    os.environ.pop(key, None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.db import Base, get_db, make_engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def client():
    # one in-memory database per test, shared across the connections TestClient opens
    engine = make_engine("sqlite://")
    engine.pool = StaticPool(engine.pool._creator)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def story(client):
    project = client.post("/api/projects", json={"name": "Payments", "jira_key": "PAY"}).json()
    return client.post(f"/api/projects/{project['id']}/stories", json={
        "key": "PAY-1",
        "title": "Transfer between own accounts",
        "description": "Customers move money between chequing and savings on the transfer page.",
        "acceptance_criteria": "AC1: Given a signed-in customer When they transfer $50 Then both balances update\n"
                               "AC2: The amount must be between $0.01 and $3,000.00\n"
                               "AC3: If the balance is too low, show an error message",
    }).json()
