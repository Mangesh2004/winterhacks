"""Data model for circulars and the events they announce.

The extractor (Bedrock) fills these models from scanned pages. Every fact keeps
where it came from: circular, page and the quoted text, so any answer shown to a
student can be traced back to an official document.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field

from .normalize import norm_label


class EventType(StrEnum):
    SCHEDULED = "scheduled"
    POSTPONED = "postponed"
    CANCELLED = "cancelled"
    RESCHEDULED = "rescheduled"
    EXTENDED = "extended"
    DECLARED = "declared"
    CLARIFIED = "clarified"
    FAKE_WARNING = "fake_warning"


class Topic(StrEnum):
    EXAM_SCHEDULE = "exam_schedule"
    EXAM_FORM = "exam_form"
    RESULT = "result"
    REVALUATION = "revaluation"
    HALL_TICKET = "hall_ticket"
    ADMISSION = "admission"
    HOLIDAY = "holiday"
    OTHER = "other"


class Cohort(BaseModel):
    """A student's own course, e.g. B.E. Computer Engineering, 2019 pattern, semester 7."""

    programme: str
    branch: str | None = None
    pattern: str | None = None
    semester: int | None = None

    def label(self) -> str:
        parts = [self.programme, self.branch, f"{self.pattern} pattern" if self.pattern else None]
        parts.append(f"Sem {self.semester}" if self.semester else None)
        return ", ".join(p for p in parts if p)


class CohortSpec(BaseModel):
    """Who a circular's event applies to. A field left empty means 'any'."""

    programme: str | None = None
    branch: str | None = None
    pattern: str | None = None
    semesters: list[int] = Field(default_factory=list)

    def covers(self, cohort: Cohort) -> bool:
        if self.programme and norm_label(self.programme) != norm_label(cohort.programme):
            return False
        if self.branch:
            if not cohort.branch:
                return False
            want, have = norm_label(self.branch), norm_label(cohort.branch)
            if want not in have and have not in want:
                return False
        if self.pattern and cohort.pattern and self.pattern != cohort.pattern:
            return False
        if self.semesters and cohort.semester and cohort.semester not in self.semesters:
            return False
        return True

    def overlaps(self, other: CohortSpec) -> bool:
        """True if some student could be covered by both specs."""
        if self.programme and other.programme:
            if norm_label(self.programme) != norm_label(other.programme):
                return False
        if self.branch and other.branch:
            a, b = norm_label(self.branch), norm_label(other.branch)
            if a not in b and b not in a:
                return False
        if self.pattern and other.pattern and self.pattern != other.pattern:
            return False
        if self.semesters and other.semesters and not set(self.semesters) & set(other.semesters):
            return False
        return True

    def describe(self) -> str:
        """Who this covers, in words: 'All courses' or 'M.E., 2017 pattern, Sem 3'."""
        parts = [self.programme, self.branch, f"{self.pattern} pattern" if self.pattern else None]
        if self.semesters:
            parts.append("Sem " + ", ".join(str(s) for s in sorted(self.semesters)))
        return ", ".join(p for p in parts if p) or "All courses"

    def key(self) -> str:
        sems = "-".join(str(s) for s in sorted(self.semesters)) or "*"
        return "|".join(
            [
                norm_label(self.programme) or "*",
                norm_label(self.branch) or "*",
                self.pattern or "*",
                sems,
            ]
        )


class Event(BaseModel):
    """One change a circular announces, e.g. 'BE Sem 7 exams postponed to 5 Jan 2027'."""

    id: str
    type: EventType
    topic: Topic
    session: str | None = None
    applies_to: list[CohortSpec] = Field(default_factory=lambda: [CohortSpec()])
    old_date: date | None = None
    new_date: date | None = None
    description: str
    quote: str | None = None
    page: int | None = None
    confidence: float = 1.0

    def applies(self, cohort: Cohort) -> bool:
        return any(spec.covers(cohort) for spec in self.applies_to)


class Circular(BaseModel):
    """One circular or public notice, official or forwarded."""

    key: str
    number: str | None = None
    issued_on: date | None = None
    office: str | None = None
    subject: str
    language: str = "mixed"
    supersedes: list[str] = Field(default_factory=list)
    cites: list[str] = Field(default_factory=list)
    events: list[Event] = Field(default_factory=list)
    source_url: str | None = None
    sha256: str | None = None
    is_official: bool = True
    number_confidence: float = 1.0
