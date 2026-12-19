"""The operations the API exposes, as plain functions returning JSON-ready dicts.

Both the Lambda handler and the local development server call these, so what
runs on a laptop is what runs on AWS.
"""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from .check import CheckResult, check_forward
from .graph import CircularGraph
from .labels import labels
from .llm import Models
from .planner import plan_actions
from .resolve import ResolvedItem, Sourced, resolve_for_cohort
from .schema import Circular, Cohort, CohortSpec, Event, EventType, Topic

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    return datetime.now(IST)


def _d(x: date | None) -> str | None:
    return x.isoformat() if x else None


def circular_json(c: Circular | None) -> dict | None:
    if c is None:
        return None
    return {
        "key": c.key,
        "number": c.number,
        "issued_on": _d(c.issued_on),
        "subject": c.subject,
        "source_url": c.source_url,
    }


def _sourced(s: Sourced) -> dict:
    e = s.event
    return {
        "fact_id": e.id,
        "type": str(e.type),
        "old_date": _d(e.old_date),
        "new_date": _d(e.new_date),
        "description": e.description,
        "quote": e.quote,
        "confidence": e.confidence,
        "circular": circular_json(s.circular),
        "replaced_by": circular_json(s.replaced_by),
    }


def _item(i: ResolvedItem, today: date) -> dict:
    return {
        "topic": str(i.topic),
        "session": i.session,
        "status": i.status(today),
        "current": [_sourced(s) for s in i.current],
        "conflicts": [_sourced(s) for s in i.conflicts],
        "history": [_sourced(s) for s in i.history],
    }


def cohort_options(graph: CircularGraph) -> dict:
    """Courses named in the stored circulars, offered as suggestions.

    Only what the circulars mention is listed. Circulars that name no course
    apply to every student, so any course typed in still gets those.
    """
    programmes, branches, patterns, semesters = set(), set(), set(), set()
    for e, _ in graph.events():
        for spec in e.applies_to:
            if spec.programme:
                programmes.add(spec.programme)
            if spec.branch:
                branches.add(spec.branch)
            if spec.pattern:
                patterns.add(spec.pattern)
            semesters.update(spec.semesters)
    return {
        "programmes": sorted(programmes),
        "branches": sorted(branches),
        "patterns": sorted(patterns),
        "semesters": sorted(semesters),
        "labels": labels(),
    }


def register_entry(c: Circular) -> dict:
    """A circular as listed in the register: who it is for and what it changes."""
    return {
        **circular_json(c),
        "topics": sorted({str(e.topic) for e in c.events}),
        "event_types": sorted({str(e.type) for e in c.events}),
        "applies_to_all": all(
            not (s.programme or s.branch or s.pattern or s.semesters)
            for e in c.events
            for s in e.applies_to
        ),
        "programmes": sorted({s.programme for e in c.events for s in e.applies_to if s.programme}),
        "supersedes": c.supersedes,
        "cites": c.cites,
    }


def get_map(
    graph: CircularGraph, cohort: Cohort, today: date, models: Models | None = None
) -> dict:
    cmap = resolve_for_cohort(graph, cohort, today)
    plan = None
    if models is not None:
        result = plan_actions(models, cmap)
        plan = {
            "accepted": [{"text": a.text, "fact_ids": a.fact_ids} for a in result.accepted],
            "rejected": [{"text": r.line.text, "reasons": r.reasons} for r in result.rejected],
        }
    return {
        "cohort": cohort.label(),
        "today": today.isoformat(),
        "items": [_item(i, today) for i in cmap.items],
        "fake_warnings": [_sourced(s) for s in cmap.fake_warnings],
        "plan": plan,
        "graph": graph.to_cytoscape(cmap.circular_keys()),
    }


def check_result_json(r: CheckResult) -> dict:
    return {
        "verdict": str(r.verdict),
        "message": r.message,
        "checked_at": r.checked_at.isoformat(),
        "official": circular_json(r.official),
        "latest": circular_json(r.latest),
        "diffs": [
            {"field": d.field, "forward": d.forward, "official": d.official} for d in r.diffs
        ],
        "candidates": [circular_json(c) for c in r.candidates],
    }


def forward_from_form(form: dict) -> Circular:
    """A forward described by hand (number, date, subject, claimed new date).

    Used when there is no image, and to confirm a number the model could not read.
    """
    from .normalize import circular_number, parse_date

    number = circular_number(form.get("number"))
    claimed = parse_date(form.get("claimed_date") or "")
    events = []
    if claimed or form.get("claimed_old_date"):
        events.append(
            Event(
                id="forward#e1",
                type=EventType(form.get("type") or "rescheduled"),
                topic=Topic(form.get("topic") or "exam_schedule"),
                old_date=parse_date(form.get("claimed_old_date") or ""),
                new_date=claimed,
                applies_to=[CohortSpec()],
                description="Claim made in the forwarded circular",
            )
        )
    return Circular(
        key="forward",
        number=number,
        issued_on=parse_date(form.get("issued_on") or ""),
        subject=form.get("subject") or "",
        events=events,
        is_official=False,
        number_confidence=1.0 if number else 0.0,
    )


def check(graph: CircularGraph, forward: Circular, now: datetime | None = None) -> dict:
    return check_result_json(check_forward(graph, forward, now or now_ist()))
