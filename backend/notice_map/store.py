"""Where circulars come from.

``LocalStore`` reads extracted circulars from data/extracted, and falls back to
the hand-labelled answer key in eval/gold so the app runs before any AWS call.
The S3/DynamoDB store used in Lambda lives in handlers/ and returns the same
``Circular`` objects.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .extract import circular_key
from .graph import CircularGraph
from .normalize import circular_number
from .schema import Circular, CohortSpec, Event, EventType, Topic

ROOT = Path(__file__).resolve().parents[2]


def circular_from_gold(gold: dict) -> Circular:
    """Build a Circular from an answer-key file (labels, not model output)."""
    number = circular_number(gold.get("circular_number"))
    key = circular_key(number, gold["sha256"])
    events = [
        Event(
            id=f"{key}#e{i + 1}",
            type=EventType(e["type"]),
            topic=Topic(e["topic"]),
            session="winter-2026",
            applies_to=[CohortSpec(**spec) for spec in e.get("applies_to") or [{}]],
            old_date=date.fromisoformat(e["old_date"]) if e.get("old_date") else None,
            new_date=date.fromisoformat(e["new_date"]) if e.get("new_date") else None,
            description=gold.get("note_en", ""),
            confidence=1.0,
        )
        for i, e in enumerate(gold.get("events", []))
    ]
    return Circular(
        key=key,
        number=number,
        issued_on=date.fromisoformat(gold["issued_on"]) if gold.get("issued_on") else None,
        office="Board of Examinations and Evaluation",
        subject=gold.get("note_en") or gold["title"],
        supersedes=gold.get("supersedes", []),
        cites=gold.get("cites", []),
        events=events,
        source_url=gold.get("url"),
        sha256=gold["sha256"],
    )


class LocalStore:
    def __init__(self, root: Path = ROOT) -> None:
        self.extracted = root / "data" / "extracted"
        self.gold = root / "eval" / "gold"

    def load(self) -> tuple[list[Circular], str]:
        """Returns the circulars and a label saying where they came from."""
        files = sorted(self.extracted.glob("*.json")) if self.extracted.exists() else []
        if files:
            out = [
                Circular.model_validate(json.loads(p.read_text("utf-8"))["circular"]) for p in files
            ]
            return out, "extracted"
        gold = [json.loads(p.read_text("utf-8")) for p in sorted(self.gold.glob("*.json"))]
        return [circular_from_gold(g) for g in gold], "answer-key"

    def graph(self) -> tuple[CircularGraph, str]:
        circulars, source = self.load()
        return CircularGraph(circulars), source
