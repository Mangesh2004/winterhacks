"""A small synthetic corpus shaped like real SPPU circulars.

These are invented test fixtures, not real circulars: numbers, dates and
subjects are made up to exercise each rule.
"""

from datetime import date

import pytest

from notice_map.graph import CircularGraph
from notice_map.schema import Circular, Cohort, CohortSpec, Event, EventType, Topic

BE_2019 = CohortSpec(programme="B.E.", pattern="2019", semesters=[7])


def make(key, number, issued, subject, events, **kw) -> Circular:
    return Circular(
        key=key,
        number=number,
        issued_on=issued,
        subject=subject,
        events=events,
        source_url=f"https://example.invalid/{key}.pdf",
        **kw,
    )


def ev(id_, type_, topic, new=None, old=None, applies=None, session="winter-2026") -> Event:
    return Event(
        id=id_,
        type=type_,
        topic=topic,
        session=session,
        new_date=new,
        old_date=old,
        applies_to=applies or [CohortSpec()],
        description=f"{type_} {topic}",
    )


@pytest.fixture
def corpus() -> list[Circular]:
    return [
        make(
            "250-2026",
            "250/2026",
            date(2026, 11, 10),
            "Winter 2026 timetable for B.E. 2019 pattern",
            [
                ev(
                    "250#1",
                    EventType.SCHEDULED,
                    Topic.EXAM_SCHEDULE,
                    new=date(2026, 12, 22),
                    applies=[BE_2019],
                )
            ],
        ),
        make(
            "296-2026",
            "296/2026",
            date(2026, 12, 16),
            "Postponement of B.E. Sem 7 examinations",
            [
                ev(
                    "296#1",
                    EventType.POSTPONED,
                    Topic.EXAM_SCHEDULE,
                    old=date(2026, 12, 22),
                    new=date(2027, 1, 5),
                    applies=[BE_2019],
                )
            ],
        ),
        make(
            "260-2026",
            "260/2026",
            date(2026, 11, 20),
            "Extension of exam form submission",
            [ev("260#1", EventType.EXTENDED, Topic.EXAM_FORM, new=date(2026, 11, 30))],
        ),
        make(
            "270-2026",
            "270/2026",
            date(2026, 11, 25),
            "Further extension of exam form submission",
            [ev("270#1", EventType.EXTENDED, Topic.EXAM_FORM, new=date(2026, 12, 5))],
            supersedes=["260/2026"],
        ),
        make(
            "notice-2026-11-21",
            None,
            date(2026, 11, 21),
            "Public notice: circular-like paper is fake",
            [ev("fake#1", EventType.FAKE_WARNING, Topic.EXAM_SCHEDULE)],
        ),
        make(
            "280-2026",
            "280/2026",
            date(2026, 12, 1),
            "Winter 2026 timetable for B.E. 2024 pattern",
            [
                ev(
                    "280#1",
                    EventType.SCHEDULED,
                    Topic.EXAM_SCHEDULE,
                    new=date(2026, 12, 28),
                    applies=[CohortSpec(programme="BE", pattern="2024", semesters=[7])],
                )
            ],
        ),
    ]


@pytest.fixture
def graph(corpus) -> CircularGraph:
    return CircularGraph(corpus)


@pytest.fixture
def priya() -> Cohort:
    return Cohort(programme="BE", branch="Computer Engineering", pattern="2019", semester=7)
