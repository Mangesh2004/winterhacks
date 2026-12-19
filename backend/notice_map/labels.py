"""Plain-English names for the codes the API returns.

The web app shows these instead of keeping its own copy, so the words a student
reads come from one place and stay in step with the data model.
"""

from __future__ import annotations

from .check import Verdict
from .schema import EventType, Topic

TOPICS: dict[str, str] = {
    Topic.EXAM_SCHEDULE: "Exam dates",
    Topic.EXAM_FORM: "Exam forms",
    Topic.RESULT: "Results",
    Topic.REVALUATION: "Revaluation",
    Topic.HALL_TICKET: "Hall tickets",
    Topic.ADMISSION: "Admissions",
    Topic.HOLIDAY: "Holidays",
    Topic.OTHER: "Other notices",
}

EVENT_TYPES: dict[str, str] = {
    EventType.SCHEDULED: "Scheduled",
    EventType.POSTPONED: "Postponed",
    EventType.CANCELLED: "Cancelled",
    EventType.RESCHEDULED: "Moved",
    EventType.EXTENDED: "Extended",
    EventType.DECLARED: "Declared",
    EventType.CLARIFIED: "Clarified",
    EventType.FAKE_WARNING: "Fake circular warning",
}

# What a forwarded message can claim, in the order the form offers them.
CLAIM_TYPES: list[str] = [
    EventType.RESCHEDULED,
    EventType.POSTPONED,
    EventType.CANCELLED,
    EventType.EXTENDED,
    EventType.SCHEDULED,
]

STATUSES: dict[str, str] = {
    "upcoming": "Upcoming",
    "past": "Over",
    "open": "Open",
    "closed": "Closed",
    "conflict": "Circulars disagree",
    "cancelled": "Cancelled, new date awaited",
    "no_date": "No date given",
}

VERDICTS: dict[str, str] = {
    Verdict.MATCH: "Matches the official circular",
    Verdict.EDITED: "Edited copy",
    Verdict.OUTDATED: "Outdated",
    Verdict.NOT_FOUND: "Not on the official list",
    Verdict.NEEDS_CONFIRMATION: "Confirm the circular number",
}

DATA_SOURCES: dict[str, str] = {
    "extracted": "Read from the official PDFs by the extraction pipeline",
    "answer-key": "Hand-checked sample of official PDFs (live extraction not connected yet)",
}


def labels() -> dict:
    return {
        "topics": {str(k): v for k, v in TOPICS.items()},
        "event_types": {str(k): v for k, v in EVENT_TYPES.items()},
        "claim_types": [str(t) for t in CLAIM_TYPES],
        "statuses": STATUSES,
        "verdicts": {str(k): v for k, v in VERDICTS.items()},
        "data_sources": DATA_SOURCES,
    }
