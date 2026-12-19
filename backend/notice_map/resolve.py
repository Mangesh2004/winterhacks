"""Stage 1 of the reasoning engine: work out the facts with code, no AI.

For one student's cohort, collect every event that applies, drop circulars that
a newer circular explicitly replaced, and within each topic keep the most recent
circular as the current position. Disagreements between circulars issued on the
same day are reported as conflicts instead of being silently resolved.
"""

from __future__ import annotations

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
    active: dict[str, Sourced] = {}
    replaced: dict[str, Sourced] = {}
    warnings: list[Sourced] = []

    graph = graph.as_of(today)
    for event, circular in graph.events():
        if event.type == EventType.FAKE_WARNING:
            warnings.append(Sourced(event, circular))
            continue
        if not event.applies(cohort):
            continue
        if graph.is_superseded(circular.key):
            latest = graph.latest_version(circular.key).latest
            replaced[event.id] = Sourced(event, circular, latest)
        else:
            active[event.id] = Sourced(event, circular)

    items: list[ResolvedItem] = []
    # Events linked by UPDATES edges are about the same thing (e.g. one exam day
    # that was scheduled, cancelled and then re-held); resolve each group alone.
    for group in graph.event_groups(set(active) | set(replaced)):
        entries = [active[i] for i in group if i in active]
        gone = sorted(
            (replaced[i] for i in group if i in replaced), key=lambda s: recency(s.circular)
        )
        if not entries:
            # Every circular in the group was replaced by one that does not
            # mention this cohort: keep it visible as history only.
            last = gone[-1].event
            items.append(ResolvedItem(last.topic, last.session, current=[], history=gone))
            continue
        entries.sort(key=lambda s: recency(s.circular))
        topic, session = entries[-1].event.topic, entries[-1].event.session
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
        history = [Sourced(s.event, s.circular, newest_circular) for s in older] + gone
        history.sort(key=lambda s: recency(s.circular))
        items.append(ResolvedItem(topic, session, current, history, conflicts))

    warnings.sort(key=lambda s: recency(s.circular))
    items.sort(key=lambda i: (str(i.topic), i.session or ""))
    return CohortMap(cohort=cohort, today=today, items=items, fake_warnings=warnings)
