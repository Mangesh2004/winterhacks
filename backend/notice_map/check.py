"""Check a forwarded circular against the official record.

Possible verdicts, in order of how they are decided:

* NEEDS_CONFIRMATION: the circular number could not be read reliably, so the
  student is asked to confirm it instead of the tool guessing.
* NOT_FOUND: no official circular has that number. This never means "fake":
  the notice may be new, college-level, or not yet published online.
* EDITED: an official circular has that number, but the forward's dates or
  claims differ from it. Both versions are shown side by side.
* OUTDATED: the forward matches an official circular that a newer one replaced.
* MATCH: the forward matches the latest official circular.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum

from rapidfuzz import fuzz

from .graph import CircularGraph
from .schema import Circular, Event

NUMBER_CONFIDENCE_FLOOR = 0.8
_TOPIC = {
    "exam_schedule": "exam",
    "exam_form": "exam form",
    "result": "result",
    "revaluation": "revaluation",
    "hall_ticket": "hall ticket",
    "admission": "admission",
    "holiday": "holiday",
    "other": "notice",
}
SUBJECT_SIMILARITY_FLOOR = 70


class Verdict(StrEnum):
    MATCH = "match"
    EDITED = "edited"
    OUTDATED = "outdated"
    NOT_FOUND = "not_found"
    NEEDS_CONFIRMATION = "needs_confirmation"


@dataclass
class FieldDiff:
    field: str
    forward: str | None
    official: str | None


@dataclass
class CheckResult:
    verdict: Verdict
    message: str
    checked_at: datetime
    official: Circular | None = None
    latest: Circular | None = None
    diffs: list[FieldDiff] = field(default_factory=list)
    candidates: list[Circular] = field(default_factory=list)


def _fmt(d: date | None) -> str | None:
    return d.strftime("%d %b %Y") if d else None


def _same_event(a: Event, b: Event) -> bool:
    return a.topic == b.topic and (a.session == b.session or not a.session or not b.session)


def _best_match(fe: Event, events: list[Event]) -> Event | None:
    """The official event a claim is about.

    One circular can announce several changes to the same topic (exams on a
    date cancelled, then moved), so prefer the one with the same action, then
    the same original date, then one that gives a new date.
    """
    same = [oe for oe in events if _same_event(fe, oe)]
    if not same:
        return None
    return max(
        same,
        key=lambda oe: (
            oe.type == fe.type,
            bool(fe.old_date) and oe.old_date == fe.old_date,
            oe.new_date is not None,
        ),
    )


def compare(forward: Circular, official: Circular) -> list[FieldDiff]:
    """Field-by-field differences between a forward and the official circular."""
    # Only material facts count: dates and actions. Subject wording is not
    # compared, because a genuine forward may be retyped, translated or cropped.
    diffs: list[FieldDiff] = []
    if forward.issued_on and official.issued_on and forward.issued_on != official.issued_on:
        diffs.append(FieldDiff("circular date", _fmt(forward.issued_on), _fmt(official.issued_on)))
    for fe in forward.events:
        match = _best_match(fe, official.events)
        if match is None:
            diffs.append(FieldDiff(f"claim: {fe.description}", fe.description, None))
            continue
        if fe.type != match.type:
            diffs.append(FieldDiff(f"{_TOPIC[fe.topic]} action", str(fe.type), str(match.type)))
        if fe.new_date and match.new_date and fe.new_date != match.new_date:
            diffs.append(
                FieldDiff(f"{_TOPIC[fe.topic]} date", _fmt(fe.new_date), _fmt(match.new_date))
            )
        elif fe.new_date and not match.new_date:
            diffs.append(FieldDiff(f"{_TOPIC[fe.topic]} date", _fmt(fe.new_date), None))
    return diffs


def nearest(graph: CircularGraph, forward: Circular, limit: int = 3) -> list[Circular]:
    """Official circulars that look closest to the forward, for 'did you mean'."""
    scored = []
    for c in graph.circulars():
        score = fuzz.token_set_ratio(forward.subject.lower(), c.subject.lower())
        if forward.issued_on and c.issued_on:
            score -= min(abs((forward.issued_on - c.issued_on).days), 30)
        scored.append((score, c))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [c for score, c in scored[:limit] if score >= SUBJECT_SIMILARITY_FLOOR - 20]


def check_forward(graph: CircularGraph, forward: Circular, now: datetime) -> CheckResult:
    stamp = now.strftime("%d %b %Y, %I:%M %p")

    if not forward.number or forward.number_confidence < NUMBER_CONFIDENCE_FLOOR:
        return CheckResult(
            Verdict.NEEDS_CONFIRMATION,
            "The circular number could not be read clearly. Please confirm the number "
            "printed on the circular so it can be checked.",
            now,
            candidates=nearest(graph, forward),
        )

    official = graph.by_number(forward.number)
    if official is None:
        return CheckResult(
            Verdict.NOT_FOUND,
            f"No official circular No. {forward.number} was found in the sources checked "
            f"as of {stamp}. This does not prove it is fake. It may be new or college-level. "
            "Check with your college before acting on it.",
            now,
            candidates=nearest(graph, forward),
        )

    chain = graph.latest_version(official.key)
    latest = chain.latest
    diffs = compare(forward, official)

    if diffs:
        newer = (
            f" Note: it has since been replaced by circular No. {latest.number}."
            if latest.key != official.key
            else ""
        )
        return CheckResult(
            Verdict.EDITED,
            f"This forward differs from official circular No. {official.number}. "
            f"Trust the official version shown alongside.{newer}",
            now,
            official=official,
            latest=latest,
            diffs=diffs,
        )

    if latest.key != official.key:
        return CheckResult(
            Verdict.OUTDATED,
            f"This matches official circular No. {official.number}, but it was replaced by "
            f"circular No. {latest.number} dated {_fmt(latest.issued_on)}. Follow the newer one.",
            now,
            official=official,
            latest=latest,
        )

    return CheckResult(
        Verdict.MATCH,
        f"This matches official circular No. {official.number} dated "
        f"{_fmt(official.issued_on)}, and it is the latest version as of {stamp}.",
        now,
        official=official,
        latest=latest,
    )
