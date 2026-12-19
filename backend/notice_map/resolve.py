"""Stage 1 of the reasoning engine: work out the facts with code, no AI.

For one student's cohort, collect every event that applies, drop circulars that
a newer circular explicitly replaced, and within each topic keep the most recent
circular as the current position. Disagreements between circulars issued on the
same day are reported as conflicts instead of being silently resolved.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from .graph import CircularGraph, recency
from .schema import Circular, Cohort, Event, EventType, Topic

DEADLINE_TOPICS = {Topic.EXAM_FORM, Topic.REVALUATION, Topic.ADMISSION}


@dataclass
class Sourced:
    event: Event
    circular: Circular
    replaced_by: Circular | None = None  # set for history entries

    def fact(self) -> dict:
        """The fact as the planner sees it. The planner may only cite these."""
        e, c = self.event, self.circular
        return {
            "fact_id": e.id,
            "type": str(e.type),
            "topic": str(e.topic),
            "session": e.session,
            "old_date": e.old_date.isoformat() if e.old_date else None,
            "new_date": e.new_date.isoformat() if e.new_date else None,
            "description": e.description,
            "circular_number": c.number,
            "circular_date": c.issued_on.isoformat() if c.issued_on else None,
            "source_url": c.source_url,
        }


@dataclass
class ResolvedItem:
    topic: Topic
    session: str | None
    current: list[Sourced]
    history: list[Sourced] = field(default_factory=list)
    conflicts: list[Sourced] = field(default_factory=list)

    def status(self, today: date) -> str:
        dates = [s.event.new_date for s in self.current if s.event.new_date]
        if self.conflicts:
            return "conflict"
        if any(s.event.type == EventType.CANCELLED for s in self.current) and not dates:
            return "cancelled"
        if not dates:
            return "no_date"
        if self.topic in DEADLINE_TOPICS:
            return "open" if max(dates) >= today else "closed"
        return "upcoming" if max(dates) >= today else "past"


@dataclass
class CohortMap:
    cohort: Cohort
    today: date
    items: list[ResolvedItem]
    fake_warnings: list[Sourced]

    def facts(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for item in self.items:
            for s in item.current + item.conflicts:
                out[s.event.id] = s.fact()
        for s in self.fake_warnings:
            out[s.event.id] = s.fact()
        return out

    def circular_keys(self) -> set[str]:
        keys = {s.circular.key for i in self.items for s in i.current + i.history + i.conflicts}
        keys.update(s.circular.key for s in self.fake_warnings)
        return keys


def resolve_for_cohort(graph: CircularGraph, cohort: Cohort, today: date) -> CohortMap:
    groups: dict[tuple[Topic, str | None], list[Sourced]] = defaultdict(list)
    replaced: dict[tuple[Topic, str | None], list[Sourced]] = defaultdict(list)
    warnings: list[Sourced] = []

    for event, circular in graph.events():
        if event.type == EventType.FAKE_WARNING:
            warnings.append(Sourced(event, circular))
            continue
        if not event.applies(cohort):
            continue
        newer = graph.superseded_by(circular.key)
        if newer:
            latest = graph.latest_version(circular.key).latest
            replaced[(event.topic, event.session)].append(Sourced(event, circular, latest))
            continue
        groups[(event.topic, event.session)].append(Sourced(event, circular))

    items: list[ResolvedItem] = []
    for (topic, session), entries in groups.items():
        entries.sort(key=lambda s: recency(s.circular))
        # "Current" means issued on the latest day. Serial numbers are not trusted
        # to order circulars within one day: a later serial is usually later, but
        # without an explicit SUPERSEDES we refuse to guess.
        newest_day = entries[-1].circular.issued_on
        current = [s for s in entries if s.circular.issued_on == newest_day]
        older = [s for s in entries if s.circular.issued_on != newest_day]

        # Several circulars issued the same day and none supersedes the others:
        # if they give different dates for the same topic, that is a conflict.
        conflicts: list[Sourced] = []
        circulars_today = {s.circular.key for s in current}
        if len(circulars_today) > 1:
            dates = {s.event.new_date for s in current}
            if len(dates) > 1:
                conflicts, current = current, []

        newest_circular = (current or conflicts)[0].circular
        history = [Sourced(s.event, s.circular, newest_circular) for s in older]
        history += replaced.pop((topic, session), [])
        history.sort(key=lambda s: recency(s.circular))
        items.append(ResolvedItem(topic, session, current, history, conflicts))

    # Topics where every circular was explicitly replaced but the replacement
    # does not mention this cohort: keep them visible as history only.
    for (topic, session), entries in replaced.items():
        items.append(ResolvedItem(topic, session, current=[], history=entries))

    warnings.sort(key=lambda s: recency(s.circular))
    items.sort(key=lambda i: (str(i.topic), i.session or ""))
    return CohortMap(cohort=cohort, today=today, items=items, fake_warnings=warnings)
