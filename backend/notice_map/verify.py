"""Final stage of the reasoning engine: code re-checks what the AI wrote.

The planner may only restate facts produced by ``resolve``. Each action line
must cite fact IDs, and every date and circular number in the line must appear
in the facts it cites. Lines that fail are dropped and reported as "could not
verify" rather than shown to the student.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .normalize import circular_number, find_dates, strip_dates

_FAKE_WORDS = re.compile(r"\b(fake|forged|false)\b|बनावट|खोटे", re.IGNORECASE)


@dataclass
class ActionLine:
    text: str
    fact_ids: list[str]


@dataclass
class Rejection:
    line: ActionLine
    reasons: list[str]


@dataclass
class VerifiedPlan:
    accepted: list[ActionLine] = field(default_factory=list)
    rejected: list[Rejection] = field(default_factory=list)


def _fact_dates(fact: dict) -> set[date]:
    out = set()
    for key in ("old_date", "new_date", "circular_date"):
        if fact.get(key):
            out.add(date.fromisoformat(fact[key]))
    return out


def check_line(line: ActionLine, facts: dict[str, dict]) -> list[str]:
    reasons: list[str] = []
    if not line.fact_ids:
        return ["cites no fact"]
    unknown = [f for f in line.fact_ids if f not in facts]
    if unknown:
        reasons.append(f"cites unknown facts: {', '.join(unknown)}")
    cited = [facts[f] for f in line.fact_ids if f in facts]

    allowed_dates = set().union(*(_fact_dates(f) for f in cited)) if cited else set()
    for d in find_dates(line.text):
        if d not in allowed_dates:
            reasons.append(f"date {d.isoformat()} is not in the cited facts")

    allowed_numbers = {f.get("circular_number") for f in cited}
    for token in re.findall(r"\d{1,5}\s*[/\-]\s*\d{4}", strip_dates(line.text)):
        number = circular_number(token)
        if number and number not in allowed_numbers:
            reasons.append(f"circular {number} is not in the cited facts")

    if _FAKE_WORDS.search(line.text) and not any(f.get("type") == "fake_warning" for f in cited):
        reasons.append("calls something fake without an official fake-circular warning")
    return reasons


def verify_plan(lines: list[ActionLine], facts: dict[str, dict]) -> VerifiedPlan:
    plan = VerifiedPlan()
    for line in lines:
        reasons = check_line(line, facts)
        if reasons:
            plan.rejected.append(Rejection(line, reasons))
        else:
            plan.accepted.append(line)
    return plan
