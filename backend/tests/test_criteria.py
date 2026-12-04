from app.services.criteria import parse_criteria, split_gwt


def ids_and_text(text):
    return [(c.id, c.text) for c in parse_criteria(text)]


def test_labelled_criteria_keep_their_numbers():
    assert ids_and_text("AC1: one\nAC-3 - three\nAC 2) two") == [("AC1", "one"), ("AC2", "two"), ("AC3", "three")]


def test_numbered_and_bulleted_lists():
    assert ids_and_text("1. first\n2) second\n- third\n* fourth") == [
        ("AC1", "first"), ("AC2", "second"), ("AC3", "third"), ("AC4", "fourth")]


def test_gherkin_blocks_are_grouped():
    text = """Scenario: happy path
    Given a user
    When they log in
    Then they see the dashboard

    Given a locked user
    When they log in
    And the password is right
    Then they see a locked message"""
    crit = parse_criteria(text)
    assert len(crit) == 2
    assert crit[0].text == "happy path Given a user When they log in Then they see the dashboard"
    assert crit[1].text.startswith("Given a locked user")


def test_plain_lines_and_blank_input():
    assert ids_and_text("one\n\ntwo") == [("AC1", "one"), ("AC2", "two")]
    assert parse_criteria("") == []
    assert parse_criteria(None) == []


def test_split_gwt():
    assert split_gwt("Given a, When b And c Then d") == {"Given": ["a"], "When": ["b", "c"], "Then": ["d"]}
