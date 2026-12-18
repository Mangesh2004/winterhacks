"""Score extracted circulars against hand-labelled answers.

Field accuracy is exact match after normalisation. Events are matched on
(type, topic, old_date, new_date); precision and recall are reported over all
events so missed and invented events both count against the extractor.
"""

from __future__ import annotations

from dataclasses import dataclass, field


def _event_key(e: dict) -> tuple:
    return (e.get("type"), e.get("topic"), e.get("old_date"), e.get("new_date"))


@dataclass
class Score:
    files: int = 0
    field_hits: dict[str, int] = field(default_factory=dict)
    true_events: int = 0
    found_events: int = 0
    matched_events: int = 0
    mistakes: list[str] = field(default_factory=list)

    def hit(self, name: str, ok: bool, title: str, expected, got) -> None:
        self.field_hits[name] = self.field_hits.get(name, 0) + int(ok)
        if not ok:
            self.mistakes.append(f"{title}: {name} expected {expected!r}, got {got!r}")

    def accuracy(self, name: str) -> float:
        return self.field_hits.get(name, 0) / self.files if self.files else 0.0

    @property
    def precision(self) -> float:
        return self.matched_events / self.found_events if self.found_events else 0.0

    @property
    def recall(self) -> float:
        return self.matched_events / self.true_events if self.true_events else 0.0


FIELDS = ("circular_number", "issued_on", "is_fake_warning", "supersedes", "cites")


def score(pairs: list[tuple[dict, dict]]) -> Score:
    """``pairs`` are (gold, extracted circular as JSON) per file."""
    s = Score()
    for gold, got in pairs:
        s.files += 1
        title = gold.get("title", gold.get("sha256", "?"))[:50]
        got_fake = any(e.get("type") == "fake_warning" for e in got.get("events", []))
        values = {
            "circular_number": (gold.get("circular_number"), got.get("number")),
            "issued_on": (gold.get("issued_on"), got.get("issued_on")),
            "is_fake_warning": (gold.get("is_fake_warning", False), got_fake),
            "supersedes": (sorted(gold.get("supersedes", [])), sorted(got.get("supersedes", []))),
            "cites": (sorted(gold.get("cites", [])), sorted(got.get("cites", []))),
        }
        for name, (want, have) in values.items():
            s.hit(name, want == have, title, want, have)

        want_events = [_event_key(e) for e in gold.get("events", [])]
        have_events = [_event_key(e) for e in got.get("events", [])]
        s.true_events += len(want_events)
        s.found_events += len(have_events)
        remaining = list(have_events)
        for key in want_events:
            if key in remaining:
                remaining.remove(key)
                s.matched_events += 1
            else:
                s.mistakes.append(f"{title}: missed event {key}")
        for key in remaining:
            s.mistakes.append(f"{title}: extra event {key}")
    return s


def report(s: Score) -> str:
    lines = [
        f"Circulars scored: {s.files}",
        "",
        "| Field | Correct |",
        "|---|---|",
    ]
    for name in FIELDS:
        lines.append(f"| {name} | {s.field_hits.get(name, 0)}/{s.files} ({s.accuracy(name):.0%}) |")
    lines += [
        "",
        f"Events: {s.matched_events} matched of {s.true_events} labelled, "
        f"{s.found_events} extracted (precision {s.precision:.0%}, recall {s.recall:.0%}).",
    ]
    if s.mistakes:
        lines += ["", "Mistakes:", *[f"- {m}" for m in s.mistakes]]
    return "\n".join(lines) + "\n"
