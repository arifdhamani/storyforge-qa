"""Deterministic test design heuristics. No LLM needed.

This is what an experienced tester does on a first read of a story: one happy path per criterion, then
boundary values around every number that looks like a limit, empty/invalid input for required fields,
and a few standard security and accessibility checks when the story touches login or forms.
The output is a draft for a human to review, same as the LLM engines.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from app.schemas import Criterion
from app.services.criteria import split_gwt


@dataclass
class Draft:
    title: str
    kind: str
    gherkin: str
    ac_refs: list[str] = field(default_factory=list)
    priority: str = "Medium"


_MONEY = r"\$?\s?(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)"
_LIMITS = [
    # (pattern, which side is valid)
    (re.compile(
        rf"\b(?:maximum|max\.?|up to|no more than|at most|cannot exceed|limit(?:ed)? (?:of|to))"
        rf"\s+(?:of\s+)?{_MONEY}\s*([a-z%]+)?",
        re.I), "max"),
    (re.compile(rf"\b(?:minimum|min\.?|at least|no less than)\s+(?:of\s+)?{_MONEY}\s*([a-z%]+)?", re.I), "min"),
    (re.compile(rf"\b{_MONEY}\s*([a-z]+)\s+(?:or (?:more|greater|above))", re.I), "min"),
    (re.compile(rf"\b{_MONEY}\s*([a-z]+)\s+(?:or (?:less|fewer|below))", re.I), "max"),
]
_BETWEEN = re.compile(rf"\bbetween\s+{_MONEY}\s+and\s+{_MONEY}\s*([a-z%]+)?", re.I)
_REQUIRED = re.compile(r"\b(required|mandatory|must (?:enter|provide|fill|select)|cannot be (?:empty|blank))\b", re.I)
_FIELD_NAME = re.compile(r"\b(?:the\s+)?([a-z][a-z ]{1,30}?)\s+(?:field|is required|is mandatory)", re.I)
_EMAIL = re.compile(r"\be-?mail\b", re.I)
_AUTH = re.compile(r"\b(log ?in|sign ?in|password|authenticat|otp|2fa|session)\w*", re.I)
_UI = re.compile(r"\b(form|page|screen|button|modal|dialog|field|link|dropdown)\b", re.I)
_ERROR = re.compile(r"\b(error|warning|validation) message\b|\bshow(?:s|n)? an? (?:error|warning)\b", re.I)


def generate(story_title: str, story_text: str, criteria: list[Criterion]) -> list[Draft]:
    drafts: list[Draft] = []
    for ac in criteria:
        drafts.append(_happy_path(ac))
        drafts.extend(_boundaries(ac))
        drafts.extend(_required_fields(ac))
        if _EMAIL.search(ac.text):
            drafts.append(_invalid_email(ac))
        if _ERROR.search(ac.text) and not any(d.kind == "negative" and ac.id in d.ac_refs for d in drafts):
            drafts.append(_error_path(ac))

    everything = f"{story_title}\n{story_text}\n" + "\n".join(c.text for c in criteria)
    all_refs = [c.id for c in criteria]
    if _AUTH.search(everything):
        drafts.append(Draft(
            title="Failed sign-in attempts do not reveal whether the account exists",
            kind="security", priority="High", ac_refs=_refs_matching(criteria, _AUTH) or all_refs[:1],
            gherkin="Given a registered user and an unregistered username\n"
                    "When each signs in with a wrong password\n"
                    "Then both see the same error message\n"
                    "And the response times are not noticeably different",
        ))
        drafts.append(Draft(
            title="Credentials are never shown, logged or cached",
            kind="security", priority="High", ac_refs=_refs_matching(criteria, _AUTH) or all_refs[:1],
            gherkin="Given the user enters their password\n"
                    "Then the field masks the input\n"
                    "And the password does not appear in the URL, browser history or application logs",
        ))
    if _UI.search(everything):
        drafts.append(Draft(
            title=f"{_short(story_title)}: keyboard-only and screen reader use",
            kind="accessibility", ac_refs=_refs_matching(criteria, _UI) or all_refs[:1],
            gherkin="Given a user who navigates with the keyboard only\n"
                    "When they complete the flow using Tab, Shift+Tab, Enter and Space\n"
                    "Then every control is reachable in a logical order with a visible focus indicator\n"
                    "And every input has a programmatic label\n"
                    "And errors are announced to assistive technology",
        ))
    return drafts


_CONDITIONAL = re.compile(r"^(?:if|when|whenever)\s+(.+?),\s*(?:then\s+)?(.+)$", re.I)


def _happy_path(ac: Criterion) -> Draft:
    gwt = split_gwt(ac.text)
    kind = "positive"
    if gwt["When"] and gwt["Then"]:
        steps = [*_steps("Given", gwt["Given"] or ["the preconditions for this criterion are met"]),
                 *_steps("When", gwt["When"]), *_steps("Then", gwt["Then"])]
        title = _capitalize(gwt["Then"][0])
    elif m := _CONDITIONAL.match(ac.text.strip().rstrip(".")):
        # "If the customer has insufficient funds, show an error" -> Given/When/Then
        condition, outcome = m.group(1), m.group(2)
        steps = [f"Given {condition}", "When the user submits", f"Then the system should {_lower_first(outcome)}"]
        title = f"{_capitalize(outcome)} when {condition}"
        if _ERROR.search(ac.text) or re.search(r"\b(not|reject|block|prevent|deny)\b", outcome, re.I):
            kind = "negative"
    else:
        steps = ["Given the preconditions for this criterion are met",
                 f"When the user completes the step covered by {ac.id}",
                 f"Then {_lower_first(ac.text.rstrip('.'))}"]
        title = ac.text
    return Draft(title=_short(title, 110), kind=kind, priority="High", ac_refs=[ac.id], gherkin="\n".join(steps))


def _boundaries(ac: Criterion) -> list[Draft]:
    out = []
    for low, high, unit in _find_ranges(ac.text):
        step = _step_for(low if low is not None else high)
        rows = []
        if low is not None:
            rows += [(low - step, "rejected"), (low, "accepted")]
        if high is not None:
            rows += [(high, "accepted"), (high + step, "rejected")]
        if low is not None and high is not None and high - low > step * 2:
            rows.insert(2, ((low + high) / 2 if step >= 1 else round((low + high) / 2, 2), "accepted"))
        def show(v, unit=unit):
            return f"${_fmt(v)}" if unit == "$" else f"{_fmt(v)} {unit}".strip()

        label = f"{show(low)} to {show(high)}" if low is not None and high is not None else (
            f"minimum {show(low)}" if low is not None else f"maximum {show(high)}")
        examples = "\n".join(f"  | {show(v)} | {res} |" for v, res in rows)
        out.append(Draft(
            title=f"Boundary values for {label} ({ac.id})",
            kind="boundary", priority="High", ac_refs=[ac.id],
            gherkin="Given the preconditions for this criterion are met\n"
                    "When the user enters <value>\n"
                    "Then the value is <result>\n"
                    f"Examples:\n  | value | result |\n{examples}",
        ))
    return out


_NOT_UNITS = {"and", "or", "the", "a", "an", "per", "in", "to", "for", "of", "each", "on"}


def _find_ranges(text: str) -> list[tuple[Decimal | None, Decimal | None, str]]:
    found = []
    for m in _BETWEEN.finditer(text):
        found.append((_num(m.group(1)), _num(m.group(2)), _unit(m.group(0), m.group(3))))
    if found:
        return found
    for pattern, side in _LIMITS:
        for m in pattern.finditer(text):
            value, unit = _num(m.group(1)), _unit(m.group(0), m.group(2))
            found.append((value, None, unit) if side == "min" else (None, value, unit))
    return found


def _unit(matched: str, raw: str | None) -> str:
    if "$" in matched:
        return "$"
    unit = (raw or "").strip()
    return "" if unit.lower() in _NOT_UNITS else unit


def _required_fields(ac: Criterion) -> list[Draft]:
    if not _REQUIRED.search(ac.text):
        return []
    fields = [f.strip() for f in _FIELD_NAME.findall(ac.text)] or ["required field"]
    return [Draft(
        title=f"{_capitalize(name)} left empty is rejected",
        kind="negative", ac_refs=[ac.id],
        gherkin=f"Given the user leaves the {name} empty\n"
                "When they submit\n"
                f"Then a message explains that the {name} is required\n"
                "And nothing is saved",
    ) for name in dict.fromkeys(fields)]


def _invalid_email(ac: Criterion) -> Draft:
    return Draft(
        title="Invalid email formats are rejected", kind="negative", ac_refs=[ac.id],
        gherkin="Given the user enters <email>\nWhen they submit\nThen they see an invalid email message\n"
                "Examples:\n  | email |\n  | plainaddress |\n  | user@ |\n  | @example.com |\n"
                "  | user@example |\n  | user @example.com |",
    )


def _error_path(ac: Criterion) -> Draft:
    return Draft(
        title=f"Error handling: {_short(ac.text, 80)}", kind="negative", ac_refs=[ac.id],
        gherkin="Given the condition that should trigger the error\n"
                "When the user performs the action\n"
                "Then the error message is shown next to the relevant input\n"
                "And the user's other input is preserved",
    )


# ---------- helpers ----------

def _refs_matching(criteria: list[Criterion], pattern: re.Pattern) -> list[str]:
    return [c.id for c in criteria if pattern.search(c.text)]


def _steps(keyword: str, clauses: list[str]) -> list[str]:
    return [f"{keyword if i == 0 else 'And'} {c}" for i, c in enumerate(clauses)]


def _num(s: str) -> Decimal:
    return Decimal(s.replace(",", "").replace("$", "").strip())


def _step_for(v: Decimal) -> Decimal:
    # whole numbers step by 1, money/decimals by one cent
    return Decimal(1) if v == v.to_integral_value() else Decimal("0.01")


def _fmt(v: Decimal | None) -> str:
    if v is None:
        return ""
    v = Decimal(v)
    return f"{v:,.2f}" if v != v.to_integral_value() else f"{int(v):,}"


def _short(text: str, n: int = 100) -> str:
    text = re.sub(r"\s+", " ", text).strip().rstrip(".")
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def _capitalize(s: str) -> str:
    return s[:1].upper() + s[1:]


def _lower_first(s: str) -> str:
    first = s.split(" ", 1)[0]
    # leave acronyms and codes alone: "OTP", "AC2", "PIN"
    if len(first) > 1 and first.upper() == first:
        return s
    return s[:1].lower() + s[1:]
