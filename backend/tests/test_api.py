import json

from notice_map.api import dispatch
from notice_map.store import LocalStore, circular_from_gold


class Fixed:
    def __init__(self, graph):
        self._graph = graph

    def graph(self):
        return self._graph, "test"


def test_health_and_unknown_route(graph):
    assert dispatch("GET", "/api/health", {}, None, Fixed(graph)) == (200, {"ok": True})
    status, body = dispatch("GET", "/api/nope", {}, None, Fixed(graph))
    assert status == 404 and "No route" in body["error"]


def test_map_for_priya_lists_current_exam_and_warning(graph):
    params = {"programme": "BE", "pattern": "2019", "semester": "7", "today": "2026-12-18"}
    status, body = dispatch("GET", "/api/map", params, None, Fixed(graph))
    assert status == 200
    exam = next(i for i in body["items"] if i["topic"] == "exam_schedule")
    assert exam["current"][0]["new_date"] == "2027-01-05"
    assert exam["history"][0]["circular"]["number"] == "250/2026"
    assert body["fake_warnings"] and body["plan"] is None
    assert any(e["data"]["rel"] == "ANNOUNCES" for e in body["graph"]["edges"])
    json.dumps(body)  # must be JSON-serialisable


def test_map_requires_programme_and_numeric_semester(graph):
    assert dispatch("GET", "/api/map", {}, None, Fixed(graph))[0] == 400
    bad = {"programme": "BE", "semester": "seven"}
    assert dispatch("GET", "/api/map", bad, None, Fixed(graph))[0] == 400


def test_check_by_form_catches_edited_date(graph):
    form = {
        "number": "296/2026",
        "issued_on": "16/12/2026",
        "subject": "Postponement of B.E. Sem 7 examinations",
        "type": "postponed",
        "claimed_date": "01/02/2027",
    }
    status, body = dispatch("POST", "/api/check", {}, form, Fixed(graph))
    assert status == 200 and body["verdict"] == "edited"
    assert body["diffs"][0]["official"] == "05 Jan 2027"


def test_image_check_without_models_is_a_clear_error(graph):
    status, body = dispatch("POST", "/api/check", {}, {"image_base64": "AAAA"}, Fixed(graph))
    assert status == 503 and "Bedrock" in body["error"]


def test_answer_key_store_resolves_real_847_reschedule():
    store = LocalStore()
    graph, origin = store.graph()
    assert origin in {"answer-key", "extracted"}
    params = {"programme": "B.E.", "pattern": "2019", "semester": "7", "today": "2026-11-20"}
    status, body = dispatch("GET", "/api/map", params, None, Fixed(graph))
    assert status == 200
    new_dates = {c["new_date"] for i in body["items"] for c in i["current"]}
    assert "2026-11-26" in new_dates  # circular 847/2026: 31 Oct exams moved to 26 Nov


def test_gold_conversion_keeps_numbers_and_cites():
    gold = {
        "sha256": "f" * 64,
        "title": "t",
        "circular_number": "793/2026",
        "issued_on": "2026-10-21",
        "cites": ["783/2026"],
        "events": [{"type": "rescheduled", "topic": "exam_schedule", "new_date": "2026-11-01"}],
    }
    c = circular_from_gold(gold)
    assert c.key == "793-2026" and c.cites == ["783/2026"]
    assert c.events[0].new_date.isoformat() == "2026-11-01"


def test_options_come_only_from_stored_circulars(graph):
    status, body = dispatch("GET", "/api/options", {}, None, Fixed(graph))
    assert status == 200
    named = {s.programme for e, _ in graph.events() for s in e.applies_to if s.programme}
    assert set(body["programmes"]) == named
    assert "MBA" not in body["programmes"] or "MBA" in named
    labels = body["labels"]
    assert labels["topics"]["exam_schedule"] and labels["verdicts"]["edited"]
    assert set(labels["claim_types"]) <= set(labels["event_types"])


def test_register_lists_circulars_newest_first_with_topics(graph):
    status, body = dispatch("GET", "/api/circulars", {}, None, Fixed(graph))
    assert status == 200
    dates = [c["issued_on"] for c in body["circulars"] if c["issued_on"]]
    assert dates == sorted(dates, reverse=True)
    assert all("topics" in c and "applies_to_all" in c for c in body["circulars"])
