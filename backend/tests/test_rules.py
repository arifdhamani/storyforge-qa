from app.generators.rules import generate
from app.services.criteria import parse_criteria


def gen(ac, title="Feature", desc=""):
    return generate(title, desc, parse_criteria(ac))


def test_every_criterion_gets_a_happy_path():
    drafts = gen("1. a thing happens\n2. another thing happens")
    assert {tuple(d.ac_refs) for d in drafts if d.kind == "positive"} == {("AC1",), ("AC2",)}


def test_gwt_criterion_becomes_real_steps():
    [d] = [d for d in gen("Given a user When they save Then a toast appears") if d.kind == "positive"]
    assert d.gherkin == "Given a user\nWhen they save\nThen a toast appears"
    assert d.title == "A toast appears"


def test_money_range_boundaries():
    [b] = [d for d in gen("AC1: amount must be between $0.01 and $3,000.00") if d.kind == "boundary"]
    rows = [r.strip() for r in b.gherkin.splitlines() if r.strip().startswith("| $")]
    assert rows == ["| $0 | rejected |", "| $0.01 | accepted |", "| $1,500 | accepted |",
                    "| $3,000 | accepted |", "| $3,000.01 | rejected |"]


def test_max_length_boundary():
    [b] = [d for d in gen("- Name can be up to 50 characters") if d.kind == "boundary"]
    assert "| 50 characters | accepted |" in b.gherkin
    assert "| 51 characters | rejected |" in b.gherkin
    assert b.title == "Boundary values for maximum 50 characters (AC1)"


def test_minimum_boundary():
    [b] = [d for d in gen("PIN must be at least 4 digits") if d.kind == "boundary"]
    assert "| 3 digits | rejected |" in b.gherkin and "| 4 digits | accepted |" in b.gherkin


def test_required_field_and_email():
    drafts = gen("The recipient email field is required")
    titles = {d.title for d in drafts}
    assert "Recipient email left empty is rejected" in titles
    assert "Invalid email formats are rejected" in titles


def test_conditional_error_criterion_is_negative():
    [d] = gen("If the balance is too low, show an error message")
    assert d.kind == "negative"
    assert d.gherkin.splitlines()[0] == "Given the balance is too low"


def test_login_story_adds_security_cases():
    drafts = gen("1. After 3 failed sign-in attempts the profile is locked", title="Sign in lockout")
    assert sum(d.kind == "security" for d in drafts) == 2


def test_ui_story_adds_accessibility_case():
    drafts = gen("- show a confirmation", desc="footer form")
    assert any(d.kind == "accessibility" for d in drafts)
