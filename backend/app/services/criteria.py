"""Split free-text acceptance criteria into numbered, referenceable items.

Handles the three formats teams actually paste out of Jira:
  * explicit labels      "AC1: ...", "AC-2 - ..."
  * lists                "1. ...", "- ...", "* ..."
  * Gherkin-ish blocks   "Given ... When ... Then ..." (And/But lines join the block)
Anything else is treated as one criterion per non-empty line.
"""
from __future__ import annotations

import re

from app.schemas import Criterion

_LABEL = re.compile(r"^\s*AC[\s\-_]*(\d+)\s*[:.)\-–]\s*(.+)$", re.I)
_LIST = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+(.+)$")
_GWT_START = re.compile(r"^\s*(Scenario:|Given\b)", re.I)
_GWT_CONT = re.compile(r"^\s*(When|Then|And|But)\b", re.I)


def parse_criteria(text: str) -> list[Criterion]:
    lines = [ln.rstrip() for ln in (text or "").splitlines()]
    items: list[str] = []
    labelled: dict[int, str] = {}

    current: list[str] = []
    scenario_header_only = False

    def flush():
        if current:
            items.append(" ".join(s.strip() for s in current))
            current.clear()

    for line in lines:
        if not line.strip():
            flush()
            continue
        if m := _LABEL.match(line):
            flush()
            labelled[int(m.group(1))] = m.group(2).strip()
            continue
        if _GWT_START.match(line):
            is_scenario = line.strip().lower().startswith("scenario:")
            # a Given directly under its "Scenario:" title belongs to the same block
            if not (current and scenario_header_only and not is_scenario):
                flush()
            scenario_header_only = is_scenario
            current.append(re.sub(r"^\s*Scenario:\s*", "", line, flags=re.I))
            continue
        scenario_header_only = False
        if _GWT_CONT.match(line) and current:
            current.append(line)
            continue
        if m := _LIST.match(line):
            flush()
            items.append(m.group(1).strip())
            continue
        if current:  # wrapped continuation of a block
            current.append(line)
        else:
            items.append(line.strip())
    flush()

    if labelled:
        # keep the author's numbering; unlabeled lines get numbers after the highest label
        out = [Criterion(id=f"AC{n}", text=t) for n, t in sorted(labelled.items())]
        nxt = max(labelled) + 1
        for t in items:
            out.append(Criterion(id=f"AC{nxt}", text=t))
            nxt += 1
        return out
    return [Criterion(id=f"AC{i}", text=t) for i, t in enumerate(items, start=1)]


def split_gwt(text: str) -> dict[str, list[str]]:
    """'Given a When b And c Then d' -> {'Given': ['a'], 'When': ['b', 'c'], 'Then': ['d']}"""
    parts = re.split(r"\b(Given|When|Then|And|But)\b", text)
    out: dict[str, list[str]] = {"Given": [], "When": [], "Then": []}
    last = None
    for token in parts:
        token = token.strip().rstrip(",;")
        if token in ("Given", "When", "Then"):
            last = token
        elif token in ("And", "But"):
            continue
        elif token and last:
            out[last].append(token)
    return out
