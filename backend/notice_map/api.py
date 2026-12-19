"""HTTP routing shared by the Lambda handler and the local dev server.

Routes:
    GET  /api/health
    GET  /api/options                      courses named in circulars, plus display labels
    GET  /api/map?programme=&branch=&pattern=&semester=[&today=YYYY-MM-DD]
    GET  /api/circulars
    POST /api/check   JSON: {"number", "issued_on", "subject", "claimed_date", ...}
                      or {"image_base64": "..."} when a vision model is available
"""

from __future__ import annotations

import base64
from datetime import date
from typing import Protocol

from .extract import extract_circular
from .graph import CircularGraph
from .llm import Models
from .normalize import circular_number
from .render import RenderedPage
from .schema import Cohort
from .service import (
    check,
    cohort_options,
    forward_from_form,
    get_map,
    now_ist,
    register_entry,
)

MAX_IMAGE_BYTES = 4 * 1024 * 1024


class GraphSource(Protocol):
    def graph(self) -> tuple[CircularGraph, str]: ...


class HttpError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _cohort(params: dict) -> Cohort:
    programme = (params.get("programme") or "").strip()
    if not programme:
        raise HttpError(400, "programme is required")
    semester = params.get("semester")
    try:
        sem = int(semester) if semester else None
    except ValueError as err:
        raise HttpError(400, "semester must be a number") from err
    return Cohort(
        programme=programme,
        branch=(params.get("branch") or None),
        pattern=(params.get("pattern") or None),
        semester=sem,
    )


def dispatch(
    method: str,
    path: str,
    params: dict,
    body: dict | None,
    source: GraphSource,
    models: Models | None = None,
) -> tuple[int, dict]:
    try:
        if method == "GET" and path == "/api/health":
            return 200, {"ok": True}
        graph, origin = source.graph()
        if method == "GET" and path == "/api/options":
            return 200, {**cohort_options(graph), "data_source": origin}
        if method == "GET" and path == "/api/circulars":
            items = sorted(graph.circulars(), key=lambda c: c.issued_on or date.min, reverse=True)
            return 200, {"circulars": [register_entry(c) for c in items], "data_source": origin}
        if method == "GET" and path == "/api/map":
            today = date.fromisoformat(params["today"]) if params.get("today") else now_ist().date()
            return 200, {**get_map(graph, _cohort(params), today, models), "data_source": origin}
        if method == "POST" and path == "/api/check":
            body = body or {}
            if body.get("image_base64"):
                if models is None:
                    raise HttpError(503, "Image checks need the vision model (AWS Bedrock).")
                png = base64.b64decode(body["image_base64"])
                if len(png) > MAX_IMAGE_BYTES:
                    raise HttpError(413, "Image too large (max 4 MB).")
                forward, _ = extract_circular(models, [RenderedPage(1, png, "")], official=False)
                if body.get("confirmed_number"):
                    forward = forward.model_copy(
                        update={
                            "number": circular_number(body["confirmed_number"]),
                            "number_confidence": 1.0,
                        }
                    )
            else:
                forward = forward_from_form(body)
            return 200, {**check(graph, forward), "data_source": origin}
        raise HttpError(404, f"No route for {method} {path}")
    except HttpError as err:
        return err.status, {"error": str(err)}
