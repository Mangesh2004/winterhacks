"""Turn rendered circular pages into a validated ``Circular``.

The model reads the page images and returns JSON (prompts/extract.md). Code
then normalises every field and lowers confidence wherever the model's answer
cannot be cross-checked, so later stages know what to trust.
"""

from __future__ import annotations

from datetime import date
from importlib import resources

from .llm import Models, parse_json_reply
from .normalize import ascii_digits, circular_number, listing_number, norm_label, parse_date
from .render import RenderedPage
from .schema import Circular, CohortSpec, Event, EventType, Topic

PROMPT = resources.files("notice_map").joinpath("prompts/extract.md").read_text("utf-8")
NEEDS_NEW_DATE = {EventType.POSTPONED, EventType.RESCHEDULED, EventType.EXTENDED}


def _iso(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return parse_date(str(value))


def _enum(cls, value, default):
    try:
        return cls(str(value).lower())
    except ValueError:
        return default


def _clamp(x, default: float = 0.5) -> float:
    try:
        return max(0.0, min(1.0, float(x)))
    except (TypeError, ValueError):
        return default


def _quote_found(quote: str | None, pages: list[RenderedPage]) -> bool | None:
    """True/False when a usable text layer exists, None when the page is image-only."""
    if not quote:
        return False
    layers = [p.text_layer for p in pages if len(p.text_layer) > 40]
    if not layers:
        return None
    needle = norm_label(ascii_digits(quote))[:60]
    return any(needle in norm_label(ascii_digits(layer)) for layer in layers)


def circular_key(number: str | None, sha: str | None) -> str:
    if number:
        return number.replace("/", "-")
    return f"sha-{(sha or 'unknown')[:12]}"


def from_model_json(
    data: dict,
    pages: list[RenderedPage],
    *,
    source_url: str | None,
    sha256: str | None,
    official: bool,
) -> Circular:
    number = circular_number(data.get("circular_number")) or circular_number(
        data.get("number_as_printed")
    )
    number_conf = _clamp(data.get("number_confidence"), 0.5)
    if data.get("circular_number") and not number:
        number_conf = min(number_conf, 0.3)  # model gave something we cannot parse
    key = circular_key(number, sha256)

    events: list[Event] = []
    for i, raw in enumerate(data.get("events") or []):
        etype = _enum(EventType, raw.get("type"), EventType.CLARIFIED)
        conf = _clamp(raw.get("confidence"), 0.5)
        new_date = _iso(raw.get("new_date"))
        if etype in NEEDS_NEW_DATE and not new_date:
            conf = min(conf, 0.4)
        found = _quote_found(raw.get("quote"), pages)
        if found is False:
            conf = min(conf, 0.5)
        specs = [
            CohortSpec(
                programme=s.get("programme"),
                branch=s.get("branch"),
                pattern=str(s["pattern"]) if s.get("pattern") else None,
                semesters=[int(x) for x in s.get("semesters") or [] if str(x).isdigit()],
            )
            for s in raw.get("applies_to") or []
        ] or [CohortSpec()]
        events.append(
            Event(
                id=f"{key}#e{i + 1}",
                type=etype,
                topic=_enum(Topic, raw.get("topic"), Topic.OTHER),
                session=raw.get("session"),
                applies_to=specs,
                old_date=_iso(raw.get("old_date")),
                new_date=new_date,
                description=str(raw.get("description") or "").strip() or "(no description)",
                quote=raw.get("quote"),
                page=raw.get("page"),
                confidence=conf,
            )
        )

    if data.get("is_fake_warning") and not any(e.type == EventType.FAKE_WARNING for e in events):
        events.append(
            Event(
                id=f"{key}#e{len(events) + 1}",
                type=EventType.FAKE_WARNING,
                topic=Topic.OTHER,
                description="The university states that a circulating notice is fake.",
                confidence=0.6,
            )
        )

    return Circular(
        key=key,
        number=number,
        issued_on=_iso(data.get("issued_on")),
        office=data.get("office"),
        subject=str(data.get("subject") or data.get("subject_as_printed") or "(no subject)"),
        language=data.get("language") or "mixed",
        supersedes=[n for n in (circular_number(x) for x in data.get("supersedes") or []) if n],
        cites=[n for n in (circular_number(x) for x in data.get("cites") or []) if n],
        events=events,
        source_url=source_url,
        sha256=sha256,
        is_official=official,
        number_confidence=number_conf,
    )


def extract_circular(
    models: Models,
    pages: list[RenderedPage],
    *,
    source_url: str | None = None,
    sha256: str | None = None,
    official: bool = True,
    listing_title: str | None = None,
) -> tuple[Circular, dict]:
    """Returns the validated circular and the raw model JSON (kept for audit).

    When the university's listing title names a circular number, code trusts it
    over the model's reading of the scan (Devanagari digits are often misread).
    """
    hints = "\n\n".join(
        f"[page {p.number} text layer, may be garbled]\n{p.text_layer[:1500]}"
        for p in pages
        if p.text_layer
    )
    text = "Extract this circular. Page images follow in order."
    if hints:
        text += "\n\nText layer hints (use only if they agree with the image):\n" + hints
    reply = models.complete(PROMPT, text, images=[p.png for p in pages])
    data = parse_json_reply(reply)
    checked = dict(data)
    listed = listing_number(listing_title)
    if listed and circular_number(data.get("circular_number")) != listed:
        checked["circular_number"] = listed
        checked["number_confidence"] = 1.0
    circular = from_model_json(
        checked, pages, source_url=source_url, sha256=sha256, official=official
    )
    return circular, data
