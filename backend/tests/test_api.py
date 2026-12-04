def test_engines_without_keys(client):
    assert client.get("/api/engines").json() == {"available": ["rules"], "default": "rules"}


def test_project_name_unique(client):
    assert client.post("/api/projects", json={"name": "Cards"}).status_code == 201
    assert client.post("/api/projects", json={"name": "Cards"}).status_code == 409


def test_story_detail_parses_criteria(client, story):
    assert [c["id"] for c in story["criteria"]] == ["AC1", "AC2", "AC3"]
    assert story["coverage_pct"] == 0


def test_generate_creates_drafts_and_logs_run(client, story):
    run = client.post(f"/api/stories/{story['id']}/generate", json={"engine": "auto"}).json()
    assert run["engine"] == "rules"
    assert run["cases_created"] >= 4
    detail = client.get(f"/api/stories/{story['id']}").json()
    assert all(tc["status"] == "draft" for tc in detail["test_cases"])
    assert detail["runs"][0]["id"] == run["id"]


def test_regenerating_skips_duplicates(client, story):
    first = client.post(f"/api/stories/{story['id']}/generate", json={}).json()
    second = client.post(f"/api/stories/{story['id']}/generate", json={}).json()
    assert second["cases_created"] == 0
    assert second["duplicates_skipped"] == first["cases_created"]


def test_unconfigured_engine_is_400(client, story):
    res = client.post(f"/api/stories/{story['id']}/generate", json={"engine": "anthropic"})
    assert res.status_code == 400
    assert "not configured" in res.json()["detail"]


def test_generate_requires_criteria(client, story):
    client.patch(f"/api/stories/{story['id']}", json={"acceptance_criteria": ""})
    assert client.post(f"/api/stories/{story['id']}/generate", json={}).status_code == 422


def test_coverage_counts_only_approved_cases(client, story):
    sid = story["id"]
    client.post(f"/api/stories/{sid}/generate", json={})
    trace = client.get(f"/api/stories/{sid}/traceability").json()
    assert trace["coverage_pct"] == 0 and trace["uncovered"] == ["AC1", "AC2", "AC3"]

    cases = client.get(f"/api/stories/{sid}").json()["test_cases"]
    ac1 = next(tc for tc in cases if tc["ac_refs"] == ["AC1"])
    client.patch(f"/api/test-cases/{ac1['id']}", json={"status": "approved"})
    trace = client.get(f"/api/stories/{sid}/traceability").json()
    assert trace["coverage_pct"] == 33
    assert trace["uncovered"] == ["AC2", "AC3"]

    client.post(f"/api/stories/{sid}/test-cases/approve-all")
    assert client.get(f"/api/stories/{sid}/traceability").json()["coverage_pct"] == 100


def test_rejected_cases_drop_out(client, story):
    sid = story["id"]
    tc = client.post(f"/api/stories/{sid}/test-cases", json={
        "title": "Manual check", "ac_refs": ["AC1"], "gherkin": "Given x\nThen y"}).json()
    assert tc["source"] == "manual"
    client.patch(f"/api/test-cases/{tc['id']}", json={"status": "rejected"})
    assert client.get(f"/api/stories/{sid}").json()["case_count"] == 0


def test_orphan_cases_are_flagged(client, story):
    sid = story["id"]
    tc = client.post(f"/api/stories/{sid}/test-cases", json={
        "title": "Refers to removed AC", "ac_refs": ["AC7"], "gherkin": "Given x\nThen y"}).json()
    assert client.get(f"/api/stories/{sid}/traceability").json()["orphan_case_ids"] == [tc["id"]]


def test_feature_export_uses_outline_for_examples(client, story):
    sid = story["id"]
    client.post(f"/api/stories/{sid}/generate", json={})
    client.post(f"/api/stories/{sid}/test-cases/approve-all")
    res = client.get(f"/api/stories/{sid}/export/feature")
    assert res.headers["content-disposition"] == 'attachment; filename="pay-1.feature"'
    text = res.text
    assert text.startswith("@PAY-1\nFeature: Transfer between own accounts")
    assert "Scenario Outline: Boundary values for $0.01 to $3,000 (AC2)" in text
    assert "    | value | result |" in text
    assert "@AC3 @negative @high" in text


def test_exports_exclude_drafts_by_default(client, story):
    sid = story["id"]
    client.post(f"/api/stories/{sid}/generate", json={})
    assert "Scenario" not in client.get(f"/api/stories/{sid}/export/feature").text
    assert "Scenario" in client.get(f"/api/stories/{sid}/export/feature?include_drafts=true").text


def test_playwright_export(client, story):
    sid = story["id"]
    client.post(f"/api/stories/{sid}/generate", json={})
    client.post(f"/api/stories/{sid}/test-cases/approve-all")
    spec = client.get(f"/api/stories/{sid}/export/playwright").text
    assert "test.describe('Transfer between own accounts'" in spec
    assert spec.count("test.fixme();") == spec.count("  test('")
    assert "await test.step('Given a signed-in customer', async () => {});" in spec


def test_xray_csv(client, story):
    import csv
    import io

    sid = story["id"]
    client.post(f"/api/stories/{sid}/generate", json={})
    client.post(f"/api/stories/{sid}/test-cases/approve-all")
    rows = list(csv.DictReader(io.StringIO(client.get(f"/api/projects/{story['project_id']}/export/xray-csv").text)))
    assert rows and {r["Test Type"] for r in rows} == {"Cucumber"}
    assert {r["Requirement"] for r in rows} == {"PAY-1"}
    assert rows[0]["Gherkin Definition"].startswith("Scenario")


def test_unknown_export_format(client, story):
    assert client.get(f"/api/stories/{story['id']}/export/pdf").status_code == 404


def test_deleting_story_cascades(client, story):
    sid = story["id"]
    client.post(f"/api/stories/{sid}/generate", json={})
    assert client.delete(f"/api/stories/{sid}").status_code == 204
    assert client.get(f"/api/stories/{sid}").status_code == 404
