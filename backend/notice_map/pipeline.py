"""The ingest pipeline, one function per Step Functions state.

    ListNew -> Map(ProcessOne, max 2 at a time) -> Snapshot -> Alert

Storage layout (S3 bucket, versioned):
    listing/<url-hash>.json      one per circular seen on SPPU's list
    raw/<sha256>.pdf             the original PDF, byte for byte
    extracted/<sha256>.json      model output, validated circular, listing info
    graph/circulars.json         snapshot the API reads
    graph/fake_warnings.json     ids already alerted on, so each alert goes once
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict

from .blobs import Blobs
from .extract import extract_circular
from .graph import CircularGraph
from .ingest import ListedCircular, parse_list, sha256
from .llm import Models
from .render import render_pdf
from .schema import Circular, EventType

MAX_PER_RUN = 10  # caps model spend if the list suddenly grows


def url_key(url: str) -> str:
    return "listing/" + hashlib.sha1(url.encode("utf-8")).hexdigest() + ".json"


def _json(data) -> bytes:
    return json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")


def list_new(blobs: Blobs, list_html: str, base_url: str) -> dict:
    seen = set(blobs.keys("listing/"))
    listed = parse_list(list_html, base_url)
    new = [asdict(c) for c in listed if url_key(c.url) not in seen]
    return {"listed": len(listed), "new": len(new), "items": new[:MAX_PER_RUN]}


def process_one(blobs: Blobs, models: Models, item: dict, fetch: Callable[[str], bytes]) -> dict:
    listing = ListedCircular(**item)
    data = fetch(listing.url)
    digest = sha256(data)
    result = {"sha256": digest, "title": listing.title}
    if blobs.get(f"extracted/{digest}.json") is None:
        blobs.put(f"raw/{digest}.pdf", data, "application/pdf")
        pages = render_pdf(data)
        circular, raw = extract_circular(
            models,
            pages,
            source_url=listing.url,
            sha256=digest,
            official=True,
            listing_title=listing.title,
        )
        record = {
            "listing": item,
            "circular": circular.model_dump(mode="json"),
            "model_raw": raw,
        }
        blobs.put(f"extracted/{digest}.json", _json(record), "application/json")
        result.update(number=circular.number, events=len(circular.events), reused=False)
    else:
        result["reused"] = True  # same PDF listed under another URL
    # Written last, so a failed run is retried next time.
    blobs.put(url_key(listing.url), _json({**item, "sha256": digest}), "application/json")
    return result


def load_extracted(blobs: Blobs) -> list[Circular]:
    out = []
    for key in blobs.keys("extracted/"):
        record = json.loads(blobs.get(key) or b"{}")
        if "circular" in record:
            out.append(Circular.model_validate(record["circular"]))
    return out


def snapshot(blobs: Blobs) -> dict:
    """Rebuild the snapshot the API reads; report fake warnings not yet alerted."""
    circulars = load_extracted(blobs)
    graph = CircularGraph(circulars)
    blobs.put(
        "graph/circulars.json",
        _json({"circulars": [c.model_dump(mode="json") for c in graph.circulars()]}),
        "application/json",
    )
    alerted = set(json.loads(blobs.get("graph/fake_warnings.json") or b"[]"))
    fresh = [
        {"fact_id": e.id, "description": e.description, "source_url": c.source_url}
        for e, c in graph.events()
        if e.type == EventType.FAKE_WARNING and e.id not in alerted
    ]
    return {"circulars": len(circulars), "new_fake_warnings": fresh}


def mark_alerted(blobs: Blobs, fact_ids: list[str]) -> None:
    alerted = set(json.loads(blobs.get("graph/fake_warnings.json") or b"[]"))
    blobs.put("graph/fake_warnings.json", _json(sorted(alerted | set(fact_ids))))
